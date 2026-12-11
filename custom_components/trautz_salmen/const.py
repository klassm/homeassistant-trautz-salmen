"""Constants for the Trautz & Salmen Adventskalender integration."""

DOMAIN = "trautz_salmen"

BASE_URL = "https://www.trautz-salmen.de"

CONF_NAME = "name"
CONF_EMAIL = "email"
CONF_AI_TASK_ENTITY = "ai_task_entity"

# hass.data[DOMAIN] keys
DATA_IMAGES = "captcha_images"
DATA_RUNNING = "adventskalender_solve_running"

SERVICE_SOLVE = "adventskalender_solve"

SUCCESS_MARKER = "Vielen Dank für die Teilnahme"
CONFIRM_MARKER = "Sind diese Werte richtig"
ERROR_LIST_SELECTOR = "ul.powermail_message_error"

# Keys of the ai_task result dict shared between ai.py and solver.py.
AI_ANTWORT = "antwort"
AI_CAPTCHA = "captcha"

MEDIA_URI_PREFIX = f"media-source://{DOMAIN}/"
CAPTCHA_MIME_TYPE = "image/png"
CAPTCHA_FILE_PREFIX = "trautz_salmen_captcha_"
