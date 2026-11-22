import os
from dotenv import load_dotenv

load_dotenv()

from app import create_app
from app.extensions import db
from app.cli import register_commands
app = create_app()
register_commands(app)

@app.shell_context_processor
def make_shell_context():
    from app import models
    return {"db": db, **{name: getattr(models, name) for name in dir(models) if not name.startswith("_") and isinstance(getattr(models, name), type)}}

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG", "0") == "1")
