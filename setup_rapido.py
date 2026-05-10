"""
J.A.R.V.I.S ULTIMATE — Setup Rapido para WiFi Lento
Detecta modelos locales y configura automaticamente.
"""

import json
import os
import subprocess
import sys
from pathlib import Path


def print_header():
    print()
    print("=" * 60)
    print("  J.A.R.V.I.S ULTIMATE — Setup Rapido")
    print("  Para conexiones lentas a internet")
    print("=" * 60)
    print()


def check_ollama():
    """Verifica si Ollama esta instalado y corriendo."""
    print("[1/4] Verificando Ollama...")
    
    # Verificar si esta instalado
    try:
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            print(f"  [✓] Ollama encontrado: {result.stdout.strip()}")
        else:
            print("  [✗] Ollama no responde")
            return False
    except FileNotFoundError:
        print("  [✗] Ollama no esta instalado")
        print()
        print("  Descarga Ollama desde: https://ollama.ai")
        print("  Es 100% gratuito y funciona offline.")
        return False
    
    # Verificar si esta corriendo
    try:
        import requests
        resp = requests.get("http://localhost:11434/api/tags", timeout=3)
        if resp.status_code == 200:
            print("  [✓] Ollama esta corriendo")
            return True
        else:
            print("  [✗] Ollama no esta corriendo")
            print()
            print("  Inicia Ollama escribiendo: ollama serve")
            return False
    except Exception:
        print("  [✗] Ollama no esta corriendo")
        print()
        print("  Inicia Ollama escribiendo: ollama serve")
        return False


def get_local_models():
    """Obtiene lista de modelos locales."""
    print()
    print("[2/4] Buscando modelos locales...")
    
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True, text=True, timeout=10
        )
        
        if result.returncode != 0:
            print("  [!] No se pudo obtener lista de modelos")
            return []
        
        lines = result.stdout.strip().split("\n")
        models = []
        
        for line in lines[1:]:  # Saltar header
            if line.strip():
                parts = line.split()
                if parts:
                    model_name = parts[0]
                    size = parts[2] if len(parts) > 2 else "?"
                    models.append({
                        "name": model_name,
                        "size": size
                    })
                    print(f"  [✓] {model_name} ({size})")
        
        if not models:
            print("  [!] No hay modelos descargados")
        
        return models
        
    except Exception as e:
        print(f"  [!] Error: {e}")
        return []


def select_best_model(models):
    """Selecciona el mejor modelo disponible."""
    print()
    print("[3/4] Seleccionando modelo...")
    
    if not models:
        print("  [!] No hay modelos disponibles")
        print()
        print("  Necesitas descargar un modelo. Opciones rapidas:")
        print()
        print("  1. qwen2.5:1.5b  (1 GB)  - Mas rapido")
        print("  2. qwen2.5:3b    (2 GB)  - Equilibrado")
        print("  3. qwen2.5:7b    (4 GB)  - Mas inteligente")
        print()
        print("  Ejemplo: ollama pull qwen2.5:3b")
        print()
        
        choice = input("  Escribe el nombre del modelo a descargar (o Enter para qwen2.5:3b): ").strip()
        if not choice:
            choice = "qwen2.5:3b"
        
        print(f"\n  Descargando {choice}... (esto puede tomar varios minutos)")
        print("  Por favor espera...\n")
        
        try:
            subprocess.run(["ollama", "pull", choice], check=True)
            print(f"\n  [✓] {choice} descargado correctamente")
            return choice
        except Exception as e:
            print(f"\n  [✗] Error al descargar: {e}")
            return None
    
    # Buscar modelos recomendados
    preferred = ["qwen2.5:3b", "qwen2.5:1.5b", "qwen2.5:7b", "llama3.2:3b", "llama3.2:1b"]
    
    for pref in preferred:
        for model in models:
            if pref in model["name"]:
                print(f"  [✓] Modelo seleccionado: {model['name']}")
                return model["name"]
    
    # Si no hay preferido, usar el primero
    selected = models[0]["name"]
    print(f"  [✓] Usando modelo disponible: {selected}")
    return selected


def save_config(model_name):
    """Guarda la configuracion."""
    print()
    print("[4/4] Guardando configuracion...")
    
    config = {
        "ollama_model": model_name,
        "ollama_base_url": "http://localhost:11434",
        "os_system": "windows",
        "whisper_model_size": "tiny",  # tiny es mas rapido
        "whisper_device": "cpu",
        "gemini_api_key": ""  # No necesitamos API key
    }
    
    config_dir = Path("config")
    config_dir.mkdir(exist_ok=True)
    
    config_file = config_dir / "api_keys.json"
    config_file.write_text(json.dumps(config, indent=2), encoding="utf-8")
    
    print(f"  [✓] Configuracion guardada en: {config_file}")
    print(f"  [✓] Modelo: {model_name}")
    print(f"  [✓] Whisper: tiny (rapido)")


def main():
    print_header()
    
    # Paso 1: Verificar Ollama
    if not check_ollama():
        print()
        print("=" * 60)
        print("  INSTALA OLLAMA PRIMERO")
        print("  https://ollama.ai")
        print("=" * 60)
        input("\nPresiona Enter para salir...")
        return
    
    # Paso 2: Obtener modelos locales
    models = get_local_models()
    
    # Paso 3: Seleccionar mejor modelo
    selected_model = select_best_model(models)
    
    if not selected_model:
        print()
        print("  [✗] No se pudo seleccionar un modelo")
        input("\nPresiona Enter para salir...")
        return
    
    # Paso 4: Guardar configuracion
    save_config(selected_model)
    
    # Resumen
    print()
    print("=" * 60)
    print("  ✓ CONFIGURACION COMPLETADA")
    print("=" * 60)
    print()
    print(f"  Modelo: {selected_model}")
    print(f"  Whisper: tiny (rapido, offline)")
    print(f"  TTS: espeak (sin necesidad de descargar)")
    print()
    print("  JARVIS esta listo para usar!")
    print()
    print("  Para iniciar: python main.py")
    print("=" * 60)
    print()
    
    input("Presiona Enter para iniciar JARVIS...")
    
    # Iniciar JARVIS
    os.system("python main.py")


if __name__ == "__main__":
    main()
