# logging_config.py
import logging
import sys
from datetime import datetime

def setup_logging():
    """
    Настраивает логирование: INFO и выше пишутся в файл и консоль.
    Формат включает время, уровень, имя модуля и сообщение.
    """
    log_format = '%(asctime)s - [%(levelname)s] - [%(name)s]: %(message)s'
    
    # Настройка базового логгера
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.FileHandler("bot.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )