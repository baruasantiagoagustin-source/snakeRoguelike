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

Crea un entorno virtual e instala las dependencias. En Windows, desde PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install pygame requests
```

En macOS o Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pygame requests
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
4. Instala `requests` si todavía no lo hiciste: `python -m pip install requests`.

No subas `firebase_config.json` ni `session.json` al repositorio. La configuración de Firebase se obtiene desde el proyecto correspondiente; no está incluida aquí.

## Datos y recursos

Los sprites y efectos de sonido están en `core/assets/`. El juego crea `core/save.json` para el progreso local y `core/session.json` para mantener una sesión de Firebase. Ambos son archivos locales y están excluidos de Git.