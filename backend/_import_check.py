import traceback

try:
    from app.main import app
    with open("import_test.txt", "w") as f:
        f.write("IMPORT_OK\n")
        f.write(str(len(app.routes)) + " routes registered\n")
        for route in app.routes:
            path = getattr(route, "path", "")
            f.write(f"{path}\n")
except Exception:
    with open("import_test.txt", "w") as f:
        f.write("IMPORT_FAILED\n")
        f.write(traceback.format_exc())
