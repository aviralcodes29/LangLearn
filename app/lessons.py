def _lesson(title, language, pairs):
    return {"title": title, "language": language,
            "words": [{"term": t, "meaning": m} for t, m in pairs]}

LESSONS = {
    "es-greetings": _lesson("Greetings", "Spanish", [("hola", "hello"), ("adiós", "goodbye"),
        ("gracias", "thank you"), ("por favor", "please"), ("buenas noches", "good night")]),
    "es-food": _lesson("Food", "Spanish", [("pan", "bread"), ("agua", "water"),
        ("manzana", "apple"), ("leche", "milk"), ("queso", "cheese")]),
    "fr-greetings": _lesson("Greetings", "French", [("bonjour", "hello"), ("au revoir", "goodbye"),
        ("merci", "thank you"), ("s'il vous plaît", "please"), ("bonne nuit", "good night")]),
    "fr-numbers": _lesson("Numbers", "French", [("un", "one"), ("deux", "two"),
        ("trois", "three"), ("quatre", "four"), ("cinq", "five")]),
}
