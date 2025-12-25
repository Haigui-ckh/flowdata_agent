from langchain_openai import ChatOpenAI
import os

# DeepSeek Configuration
# Please fill in your API Key here or set it as an environment variable 'DEEPSEEK_API_KEY'
# TODO: Replace 'your-api-key-here' with your actual DeepSeek API Key if not using environment variables
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sk-b4109892566940658f3050820180791c")

MODEL_CONFIG = {
    "model": "deepseek-chat",
    # "model_provider": "openai",  # DeepSeek is OpenAI-compatible
    "temperature": 0,
    "api_key": DEEPSEEK_API_KEY,
    "base_url": "https://api.deepseek.com/v1"
}

def get_llm():
    """
    Initialize and return the LLM based on configuration.
    """
    if MODEL_CONFIG["api_key"] != "sk-b4109892566940658f3050820180791c":
        print("Warning: DEEPSEEK_API_KEY is not set. Please set it in src/config.py or environment variables.")

    # Direct instantiation of ChatOpenAI to avoid init_chat_model potential issues
    return ChatOpenAI(**MODEL_CONFIG)
