@echo off
chcp 65001 > nul
title J.A.R.V.I.S ULTIMATE — Setup Rapido
color 0b
cls

echo.
echo =====================================================
echo   J.A.R.V.I.S ULTIMATE — Configuracion Rapida
echo =====================================================
echo.
echo  Tu WiFi es lento, vamos a configurar un modelo
echo  pequeno que funcione bien en tu PC.
echo.
echo =====================================================
echo.

echo [1/3] Verificando Ollama...
ollama --version > nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Ollama no esta instalado.
    echo.
    echo Descarga Ollama desde: https://ollama.ai
    echo Es gratis y funciona 100%% offline.
    echo.
    pause
    exit
)

echo [✓] Ollama encontrado
echo.

echo [2/3] Verificando modelos descargados...
echo.
echo Modelos disponibles en tu PC:
ollama list
echo.

echo [3/3] Configurando JARVIS...
echo.

REM Crear config con modelo por defecto pequeño
python -c "
import json, os
config = {
    'ollama_model': 'qwen2.5:3b',
    'ollama_base_url': 'http://localhost:11434',
    'os_system': 'windows',
    'whisper_model_size': 'tiny',
    'whisper_device': 'cpu'
}
os.makedirs('config', exist_ok=True)
with open('config/api_keys.json', 'w') as f:
    json.dump(config, f, indent=2)
print('[✓] Configuracion creada')
"

echo.
echo =====================================================
echo.
echo  MODELOS RECOMENDADOS PARA WIFI LENTO:
echo.
echo  1. qwen2.5:1.5b  (1 GB)  - Mas rapido, menos inteligente
echo  2. qwen2.5:3b    (2 GB)  - Buen equilibrio
echo  3. qwen2.5:7b    (4 GB)  - Mas inteligente, mas lento
echo.
echo  Si ya tienes un modelo, editalo en:
echo  config/api_keys.json
echo.
echo  Para descargar uno nuevo:
echo  ollama pull qwen2.5:3b
echo.
echo =====================================================
echo.
echo  Presiona cualquier tecla para iniciar JARVIS...
pause > nul

python main.py
