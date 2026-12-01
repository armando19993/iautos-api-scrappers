def ejecutar(globales):
    pruebas = [v for k, v in sorted(globales.items()) if k.startswith("test_") and callable(v)]
    fallos = 0
    for prueba in pruebas:
        try:
            prueba()
            print(f"ok {prueba.__name__}")
        except Exception as e:
            fallos += 1
            print(f"FALLO {prueba.__name__}: {type(e).__name__}: {e}")
    return 1 if fallos else 0
