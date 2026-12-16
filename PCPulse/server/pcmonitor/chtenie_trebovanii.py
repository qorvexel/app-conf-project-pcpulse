import html
import re

# Преобразует HTML из требований игры в обычный текст.
def ochistit_tekst(value):
    return re.sub(
        r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    ).strip()


# Извлекает объём памяти из строки системных требований.
def trebuemaya_pamyat(text):
    text = ochistit_tekst(text)
    patterns = [
        r"(?<!video )(?<!graphics )\b(?:Memory|RAM|Оперативная память|ОЗУ)\s*:\s*(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)",
        r"(\d+(?:[.,]\d+)?)\s*(GB|ГБ|MB|МБ)\s+(?:RAM|ОЗУ)\b",
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text, flags=re.I)
        if matches:
            numbers = [
                float(n.replace(",", "."))
                / (1024 if unit.lower() in ("mb", "мб") else 1)
                for n, unit in matches
            ]
            return max(numbers)
    return None
