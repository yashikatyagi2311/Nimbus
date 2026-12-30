"""Vercel Python entry point."""
from flask import Flask
from server import app as console_app

app = Flask(__name__, static_folder=None)
app.wsgi_app = console_app
