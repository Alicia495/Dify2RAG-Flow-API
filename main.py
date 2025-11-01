import os
import secrets
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError
from dotenv import load_dotenv
import requests
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
def load_env():
    env_path = '.env'
    if not os.path.exists(env_path):
        logger.warning(".env file not found. Creating one with default values.")
        with open(env_path, 'w') as f:
            f.write("RAG_FLOW_API_URL=\n")
            f.write("RAG_FLOW_API_KEY=\n")
        logger.warning("Please fill in the RAG_FLOW_API_URL and RAG_FLOW_API_KEY in the .env file.")

    load_dotenv(dotenv_path=env_path)

    api_key = os.getenv("API_KEY")
    if not api_key:
        logger.info("API_KEY not found in .env file. Generating a new one.")
        api_key = secrets.token_urlsafe(32)
        with open(env_path, 'a') as f:
            f.write(f"\nAPI_KEY={api_key}\n")
        logger.info(f"Generated and saved a new API_KEY to .env file.")
    
    return api_key

API_KEY = load_env()
RAG_FLOW_API_URL = os.getenv("RAG_FLOW_API_URL")
RAG_FLOW_API_KEY = os.getenv("RAG_FLOW_API_KEY")

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

security = HTTPBearer()

# Dependency to verify the API key
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.scheme != "Bearer" or credentials.credentials != API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials

# Dify Request Models
class RetrievalSetting(BaseModel):
    top_k: int
    score_threshold: float

class DifyRetrievalRequest(BaseModel):
    knowledge_id: str
    query: str
    retrieval_setting: RetrievalSetting
    metadata_condition: dict | None = None

# Dify Response Models
class RecordMetadata(BaseModel):
    path: str | None = None
    description: str | None = None

class DifyRecord(BaseModel):
    content: str
    score: float
    title: str
    metadata: RecordMetadata | None = None

class DifyRetrievalResponse(BaseModel):
    records: list[DifyRecord]


@app.post("/retrieval", response_model=DifyRetrievalResponse)
async def retrieval(request: Request, token: str = Depends(get_current_user)):
    """
    Accepts a query from Dify, retrieves relevant documents from RAG Flow,
    and returns them in the format Dify expects.
    """
    try:
        request_body = await request.json()
        logger.debug(f"Received raw request body from Dify: {request_body}")
        dify_request = DifyRetrievalRequest(**request_body)
    except ValidationError as e:
        logger.error(f"Pydantic validation error for DifyRetrievalRequest: {e.errors()}")
        raise HTTPException(status_code=422, detail=e.errors())
    except Exception as e:
        logger.error(f"Error parsing request body: {e}")
        raise HTTPException(status_code=422, detail=f"Invalid request body: {e}")

    logger.debug(f"Received parsed request from Dify: {dify_request.model_dump_json()}")
    
    if not RAG_FLOW_API_URL or not RAG_FLOW_API_KEY:
        raise HTTPException(status_code=500, detail="RAG Flow API URL or Key is not configured in .env file.")

    # Prepare request for RAG Flow API
    rag_flow_endpoint = f"{RAG_FLOW_API_URL}/api/v1/retrieval"
    headers = {
        "Authorization": f"Bearer {RAG_FLOW_API_KEY}",
        "Content-Type": "application/json"
    }
    
    # Assuming knowledge_id from Dify maps to dataset_ids in RAG Flow
    payload = {
        "question": dify_request.query,
        "dataset_ids": [dify_request.knowledge_id],
        "top_k": dify_request.retrieval_setting.top_k,
        "similarity_threshold": dify_request.retrieval_setting.score_threshold,
    }
    if dify_request.metadata_condition is not None:
        payload["metadata_condition"] = dify_request.metadata_condition
    logger.debug(f"Sending request to RAG Flow: {payload}")

    try:
        response = requests.post(rag_flow_endpoint, headers=headers, json=payload)
        response.raise_for_status()
        rag_flow_data = response.json()
        logger.debug(f"Received response from RAG Flow: {rag_flow_data}")

        # Transform RAG Flow response to Dify's expected format
        records = []
        if rag_flow_data.get("code") == 0 and "data" in rag_flow_data and "chunks" in rag_flow_data["data"]:
            for chunk in rag_flow_data["data"]["chunks"]:
                title = chunk.get("document_keyword", "Untitled")
                records.append(
                    DifyRecord(
                        content=chunk.get("content", ""),
                        score=chunk.get("similarity", 0.0),
                        title=title,
                        metadata=RecordMetadata(
                            path=title,
                            description=f"Document ID: {chunk.get('document_id')}"
                        )
                    )
                )
        
        dify_response = DifyRetrievalResponse(records=records)
        logger.debug(f"Sending response to Dify: {dify_response.model_dump_json()}")
        return dify_response

    except requests.exceptions.RequestException as e:
        logger.error(f"Error calling RAG Flow API: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve data from RAG Flow: {e}")
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
