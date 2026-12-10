"""Application factory for DataLens."""
import os

from flask import Flask

from .dataset_handler import DatasetHandler
from .routes import bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "secret-key"  # needed for flash messages
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB upload cap
    app.config["PER_PAGE"] = 10
    app.config["DATASET_DIR"] = os.path.normpath(os.path.join(app.root_path, "..", "datasets"))
    if test_config:
        app.config.update(test_config)

    handler = DatasetHandler()                      # one dataset per app instance
    app.extensions["datalens_handler"] = handler

    @app.context_processor
    def inject_dataset():
        return {"dataset": handler}

    app.register_blueprint(bp)
    return app
