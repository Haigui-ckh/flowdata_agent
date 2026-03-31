import logging
import os
from datetime import datetime

def setup_logger(run_id: str = None) -> logging.Logger:
    """
    Sets up a logger that writes to a new file in the 'logs' directory for each run.
    """
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)

    if not run_id:
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
    log_file = os.path.join(log_dir, f"agent_run_{run_id}.log")

    # Create a custom logger
    logger = logging.getLogger(f"AgentLogger_{run_id}")
    logger.setLevel(logging.DEBUG)
    
    # Avoid adding handlers multiple times if logger already exists
    if not logger.handlers:
        # File Handler
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        
        # Optional: Add console handler if you also want to see it in terminal
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(levelname)-8s | %(message)s')
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)

    return logger

# Create a default global logger instance (will be re-initialized per run if needed)
agent_logger = setup_logger()