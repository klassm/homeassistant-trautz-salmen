"""Constants for the Trautz & Salmen Adventskalender integration."""

DOMAIN = "trautz_salmen"

BASE_URL = "https://www.trautz-salmen.de"

CONF_NAME = "name"
CONF_EMAIL = "email"
CONF_AI_TASK_ENTITY = "ai_task_entity"

# hass.data[DOMAIN] keys
DATA_ENTRIES = "entries"
DATA_IMAGES = "captcha_images"

SERVICE_SOLVE = "solve"

SUCCESS_MARKER = "Vielen Dank für die Teilnahme"
CONFIRM_MARKER = "Sind diese Werte richtig"
ERROR_MARKER = "powermail_message_error"
