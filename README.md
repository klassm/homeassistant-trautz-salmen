# homeassistant-trautz-salmen

Home Assistant integration for the [Trautz & Salmen](https://www.trautz-salmen.de)
Adventskalender quiz. Every day in December (1–24) it fetches the door page,
solves the quiz question *and* the math captcha with a configurable
`ai_task` entity (must be image-capable), and submits the participation form
for every configured account — including the confirmation step.

## Setup

1. Add this repository to HACS as a custom repository.
2. Restart Home Assistant.
3. Settings → Devices & Services → Add Integration →
   **Trautz & Salmen Adventskalender**.
4. Add one entry per account: name, e-mail address and the `ai_task` entity
   that solves the quiz. Multiple accounts = multiple entries.

## Usage

The integration provides the action `trautz_salmen.solve`:

| field    | description                                            |
| -------- | ------------------------------------------------------ |
| `day`    | Adventskalender day (1–24), defaults to today in December |
| `submit` | `true` (default) submits; `false` only solves           |

It solves for **all** configured accounts and returns
`{"results": [{name, email, day, url, question, antwort, captcha, submitted, ok, error}]}`.

### Example automation

```yaml
alias: Adventskalender
description: Solve the daily quiz for all accounts, randomly 07:00-08:00
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - delay: "{{ range(1, 3600) | random }}"
  - action: trautz_salmen.solve
    response_variable: advent
  - action: notify.mobile_app_pixel_10_pro
    data:
      title: Adventskalender
      message: >
        {% for r in advent.results %}
        Tag {{ r.day }}: {{ r.antwort }} für {{ r.email }}
        {% if not r.ok %} – FEHLER: {{ r.error }}{% endif %}
        {% endfor %}
```

## Development

```bash
uv sync --extra dev
uv run ruff check --fix custom_components tests
uv run ruff format custom_components tests
uv run pytest tests/
```
