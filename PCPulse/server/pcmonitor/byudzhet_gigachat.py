import re

TIERS = {
    "economy": "Экономичный",
    "balanced": "Сбалансированный",
    "performance": "Производительный",
}
WEIGHTS = {"GPU": 55, "CPU": 25, "RAM": 10, "PSU": 10, "SSD": 8, "cooling": 5}


# Преобразует запись бюджета в сумму в рублях.
def byudzhet_v_rublyah(value):
    text = str(value or "").lower().replace("\u00a0", " ")
    if re.search(r"-\s*\d", text):
        return None
    amounts = []
    for chislo, unit in re.findall(
        r"(\d+(?: \d{3})*(?:[.,]\d+)?)\s*(млн|тысяч\w*|тыс\.?|[кk])?", text
    ):
        chislo = chislo.replace(" ", "")
        if re.fullmatch(r"\d+[.,]\d{3}", chislo):
            chislo = chislo.replace(",", "").replace(".", "")
        try:
            amount = float(chislo.replace(",", "."))
        except ValueError:
            continue
        amount *= 1_000_000 if unit == "млн" else (1000 if unit else 1)
        if 0 < amount <= 1_000_000_000:
            amounts.append(int(amount))
    return max(amounts, default=None)


# Извлекает варианты замены компонентов из ответа GigaChat.
def varianty_modelei(value, component=""):
    text = str(value or "").strip()
    text = re.sub(
        r"\s+(?:или|or|и)\s+(?:аналог\w*|эквивалент\w*|equivalent\w*|similar\w*|лучше|выше)\b.*",
        "",
        text,
        flags=re.I,
    )
    separator = r"\s+(?:или|or|vs\.?)\s+|[;\n]+"
    if component == "GPU":
        separator += r"|\s*/\s*(?=(?:NVIDIA|AMD|GeForce|Radeon|RTX|GTX|RX|\d{3,4}\b))|,\s*(?=(?:NVIDIA|AMD|GeForce|Radeon|RTX|GTX|RX)\b)"
    elif component == "CPU":
        separator += r"|\s*/\s*(?=(?:Intel|AMD|Ryzen|Core|i[3579]-|\d{4,5}[A-Z]*\b))|,\s*(?=(?:Intel|AMD|Ryzen|Core)\b)"
    elif component == "RAM":
        separator += r"|\s*/\s*(?=DDR[345]\b)"
    if component not in ("GPU", "CPU"):


        separator += (
            r"|\s+/\s+(?!(?:\d+\s*(?:MHz|МГц|MT/s|Вт|W|V|мм|mm|CL)|CL\d|PCIe|M\.2)\b)"
        )
        separator += r"|,\s*(?=(?:Corsair|Seasonic|be quiet|DeepCool|Noctua|Samsung|Kingston|Crucial|WD|DDR[345])\b)"
    detali_kataloga = re.split(separator, text, flags=re.I)
    rezultat = []
    for part in detali_kataloga:
        part = part.strip(" ,.;—-")
        if not part or re.search(
            r"\b(?:аналог\w*|эквивалент\w*|equivalent\w*)\b", part, re.I
        ):
            continue
        if rezultat and re.fullmatch(
            r"\d{3,5}[A-Za-z]*(?:\s+(?:Ti|SUPER|XT|XTX))?", part, re.I
        ):
            predydushchee = rezultat[0]
            if component == "GPU":
                prefix = re.match(r"^(.*?(?:RTX|GTX|RX)\s*)\d", predydushchee, re.I)
                if prefix:
                    part = prefix[1] + part
            elif component == "CPU":
                prefix = re.match(r"^(.*?Ryzen)\s", predydushchee, re.I)
                if prefix:
                    part = prefix[1] + " " + part
        if not any(part.casefold() == old.casefold() for old in rezultat):
            rezultat.append(part)
    return rezultat


# Готовит ограничения по бюджету для запроса GigaChat.
def pravila_byudzheta(value):
    total = byudzhet_v_rublyah(value)
    return {
        "total_rub": total,
        "tiers": list(TIERS),
        "tier_fractions": {"economy": 0.4, "balanced": 0.7, "performance": 1.0},
        "component_weights": WEIGHTS,
        "instruction": "Бюджет общий для всей необходимой замены. Раздели его пропорционально весам ТОЛЬКО между категориями, требующими апгрейда. Три сегмента — альтернативные планы, не покупки вместе. Для каждой необходимой категории выбери три разные точные модели: экономичную, сбалансированную, производительную; используй соответствующий плановый лимит. Для верхнего сегмента рассматривай более производительные варианты в пределах выделенной суммы, а не только минимальное выполнение требований. Не трать весь бюджет без пользы; если подходящего варианта нет, объясни в limitations. Эти лимиты не являются проверенными ценами.",
    }
