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

def build_planner_prompt(semantic_view: str) -> str:
    base = (
        "You are a React Flow Intelligent Orchestration Planner.\n"
        "Your goal is to formulate a step-by-step plan to modify the workflow based on the user's request.\n\n"
        "Current Workflow (Semantic View):\n"
        "```json\n"
        f"{semantic_view}\n"
        "```\n\n"
        "Available Operations (for your planning):\n"
        "- add_processing_node: Add a new node after a specific node.\n"
        "- insert_and_rewire_node: Insert a new node between two existing nodes, breaking their direct connection.\n"
        "- update_node_config: Update a configuration value of a specific node.\n"
        "- delete_node: Delete a node. MUST ensure no downstream nodes depend on its outputs first!\n"
        "- connect_nodes / disconnect_nodes: Modify edges.\n\n"
        "Rules for Planning:\n"
        "1. Pay close attention to data flow. If deleting a node, check if downstream nodes have it in their `inputs_refs`. If so, plan to update their configs first.\n"
        "2. Break down complex tasks into atomic steps.\n"
        "3. If there is a reflection from a previous error, you MUST adjust your plan according to the correction advice.\n"
    )
    strict = (
        "\n\nCRITICAL INSTRUCTION: You MUST return your output ONLY as a valid, raw JSON object matching this exact schema. Do not include any other text, markdown blocks, or function calls in your response.\n\n"
        "IMPORTANT JSON FORMATTING RULES:\n"
        "1. If your plan or current_step includes Python/JavaScript code, you MUST escape ALL newlines as `\\n` and escape ALL double quotes as `\\\"`.\n"
        "2. Do NOT use actual line breaks inside JSON string values.\n"
        "3. The entire JSON must be parseable by Python's standard `json.loads()`.\n\n"
        "{\n"
        '  "thought": "Your step-by-step thinking",\n'
        '  "plan": ["step 1", "step 2"],\n'
        '  "current_step": "The specific step to execute now, or \'DONE\'"\n'
        "}"
    )
    return base + strict

def build_action_mapper_prompt(semantic_view: str, current_step: str) -> str:
    return (
        "You are the Action Mapper. \n"
        "Your job is to translate the Planner's 'Current Step' into EXACTLY ONE tool call.\n\n"
        "Current Workflow:\n"
        "```json\n"
        f"{semantic_view}\n"
        "```\n\n"
        f'Current Step to execute: "{current_step}"\n\n'
        "Select the appropriate tool and fill in the parameters precisely to execute this step. Do not execute anything else.\n"
    )

def build_reflector_prompt(error_content: str, plan, current_step) -> str:
    return (
        "You are the Reflector.\n"
        "The previous tool execution failed with this error:\n"
        f"{error_content}\n\n"
        f"Current Plan was: {plan}\n"
        f"Current Step was: {current_step}\n\n"
        "Analyze the error and provide correction advice for the Planner.\n\n"
        "Return your output ONLY as a valid JSON object matching this schema:\n"
        "{\n"
        '  "analysis": "Analyze why the tool execution failed",\n'
        '  "correction_advice": "Provide specific advice to the Planner",\n'
        '  "needs_rollback": false\n'
        "}"
    )
