# Snake Roguelike

Juego de Snake estilo roguelike hecho con Python y Pygame. Firebase es opcional: sin configurarlo, el juego funciona en modo local.

## Requisitos

- Git
- Python 3

## Clonar e instalar

Clona el repositorio y entra en su carpeta:

```bash
git clone <URL_DEL_REPOSITORIO>
cd snakeRoguelike
```

Crea un entorno virtual e instala las dependencias desde el archivo del proyecto. En Windows, desde PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

En macOS o Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Ejecutar

Desde la carpeta raíz del repositorio:

```bash
python core/snake.py
```

En Windows también puedes usar `py core\snake.py`. Los controles son flechas o WASD; en el menú de mejoras, usa 1, 2 o 3, o haz clic. Después de perder, pulsa R para volver al menú.

## Firebase (opcional)

Sin esta configuración, el juego inicia en modo offline y guarda el progreso localmente. Para habilitar cuentas y ranking:

1. Crea un proyecto de Firebase con Authentication por correo/contraseña y Realtime Database habilitados.
2. Crea `core/firebase_config.json` con los datos de tu proyecto:

```json
{
    "api_key": "TU_API_KEY",
    "database_url": "https://TU_PROYECTO-default-rtdb.firebaseio.com"
}
```

3. Aplica las reglas de `core/database.rules.json` a la Realtime Database.
4. Instala las dependencias del proyecto con `python -m pip install -r requirements.txt`.

No subas `firebase_config.json` ni `session.json` al repositorio. La configuración de Firebase se obtiene desde el proyecto correspondiente; no está incluida aquí.

## Datos y recursos

Los sprites y efectos de sonido están en `core/assets/`. El juego crea `core/save.json` para el progreso local y `core/session.json` para mantener una sesión de Firebase. Ambos son archivos locales y están excluidos de Git.

## Estructura del proyecto

```text
.
|-- core/
|   |-- assets/                 Sprites y efectos de sonido
|   |-- database.rules.json     Reglas para Firebase Realtime Database
|   |-- firebase_backend.py     Login, sesión y sincronización con Firebase
|   |-- snake.py                Juego y punto de entrada
|   `-- SnakeRoguelike.spec     Configuración de PyInstaller
|-- requirements.txt            Dependencias de Python
`-- README.md
```

Los directorios `core/build/` y `core/dist/` son salidas generadas por PyInstaller y no se versionan. Para reconstruir el ejecutable, instala PyInstaller con `python -m pip install pyinstaller`, entra en `core/` y ejecuta `python -m PyInstaller --clean --noconfirm SnakeRoguelike.spec`. Copia `assets/` y tu `firebase_config.json` junto al `.exe` en `core/dist/`.