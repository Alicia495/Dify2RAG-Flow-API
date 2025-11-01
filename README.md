# Dify2RAG-Flow-API

このプロジェクトは、DifyのRetrieval APIとRAG Flow APIを連携させるためのアダプターです。Difyからの検索リクエストを受け取り、RAG Flow APIに変換して送信し、その結果をDifyが期待する形式で返します。

## 機能

- Dify Retrieval APIからのリクエストを処理
- RAG Flow APIへのリクエストを変換・送信
- RAG Flow APIからのレスポンスをDify形式に変換
- APIキーによる認証

## セットアップ

### 1. 環境変数の設定

`.env` ファイルを作成し、以下の変数を設定してください。

```
API_KEY=あなたのDifyからのAPIキー (自動生成されますが、任意で設定可能)
RAG_FLOW_API_URL=RAG Flow APIのエンドポイントURL
RAG_FLOW_API_KEY=RAG Flow APIの認証キー
```

`API_KEY` が `.env` ファイルに存在しない場合、アプリケーション起動時に自動的に生成されます。

### 2. 依存関係のインストール

Pythonの依存関係をインストールします。

```bash
pip install -r requirements.txt
```

### 3. アプリケーションの実行

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

またはDockerを使用する場合:

```bash
docker-compose up --build
```

## APIエンドポイント

### `POST /retrieval`

Difyからの検索リクエストを受け取り、RAG Flow APIに転送して結果を返します。

**リクエストボディの例:**

```json
{
  "knowledge_id": "your_knowledge_base_id",
  "query": "検索クエリ",
  "retrieval_setting": {
    "top_k": 3,
    "score_threshold": 0.7
  },
  "metadata_condition": {}
}
```

**レスポンスボディの例:**

```json
{
  "records": [
    {
      "content": "取得されたドキュメントの内容",
      "score": 0.85,
      "title": "ドキュメントのタイトル",
      "metadata": {
        "path": "ドキュメントのパス",
        "description": "ドキュメントの説明"
      }
    }
  ]
}
```

## 開発

### 依存関係

- FastAPI
- Uvicorn
- python-dotenv
- requests

### Docker

`Dockerfile` と `docker-compose.yml` が提供されており、Docker環境でのデプロイが可能です。
