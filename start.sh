#!/bin/bash
set -e

# На Replit репозиторий обычно клонируется в подпапку — заходим в неё,
# если она есть (имя совпадает с этой папкой при клоне).
if [ -d "./assistant" ]; then
    cd ./assistant
fi

# Replit сам задаёт $PORT; локально стартуем на 5000.
export PORT="${PORT:-5000}"
export HOST="0.0.0.0"
export FLASK_DEBUG="0"

python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements-server.txt
python app.py
