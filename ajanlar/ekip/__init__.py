import os

# LangGraph'ın yanında gelen LangSmith, ortam değişkeni açıksa soruları dışarıya yollar. Burada kapatılır.
for _ad in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING", "LANGSMITH_TRACING_V2"):
    os.environ[_ad] = "false"
