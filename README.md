# Coin Forge

Juego incremental ("clicker") hecho con Django como proyecto de aprendizaje. Se
hace clic para ganar monedas, se compran mejoras de clic y generadores
automáticos. El estado se persiste por usuario en la base de datos, así que
**hay que estar logueado para jugar**.

El proyecto se divide en tres apps:

- **`clicker`** — el juego (lógica en `services/`, HTTP en `views/`).
- **`accounts`** — autenticación (registro, login, logout).
- **`bank`** — bóveda de monedas por usuario.

## Requisitos

- Python 3.11+
- pip / venv

## Puesta en marcha

```bash
# 1. Clonar y entrar al proyecto
cd django-training

# 2. Crear y activar el entorno virtual
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar las variables de entorno
cp .env.example .env             # y editá los valores (ver más abajo)

# 5. Aplicar migraciones
python manage.py migrate

# 6. (Opcional) crear un superusuario para el admin
python manage.py createsuperuser

# 7. Levantar el servidor de desarrollo
python manage.py runserver
```

La app queda disponible en http://127.0.0.1:8000/

> Con el entorno virtual activado alcanza con `python`. Si preferís no
> activarlo, prefijá los comandos con `.venv/bin/python` (ej.
> `.venv/bin/python manage.py runserver`).

## Variables de entorno

La configuración sensible se lee de un archivo `.env` (no versionado). Copiá
`.env.example` a `.env` y completá:

| Variable        | Descripción                                              | Default                     |
| --------------- | -------------------------------------------------------- | --------------------------- |
| `SECRET_KEY`    | Clave secreta de Django (obligatoria).                   | —                           |
| `DEBUG`         | `True` en desarrollo, `False` en producción.             | `False`                     |
| `ALLOWED_HOSTS` | Hosts permitidos separados por coma.                     | `[]`                        |
| `DATABASE_URL`  | URL de la base de datos. Si se omite, usa SQLite local.  | `sqlite:///db.sqlite3`      |

## Cómo jugar

1. Registrate en `/accounts/register/` (o logueate en `/accounts/login/`).
2. Entrá a la página principal (`/`) y empezá a clickear.
3. Comprá mejoras de clic y generadores automáticos con las monedas.

## Comandos útiles

```bash
python manage.py test            # correr todos los tests
python manage.py test clicker    # tests de una sola app
python manage.py check           # chequeos del sistema
python manage.py makemigrations  # generar migraciones tras tocar models.py
python manage.py migrate         # aplicar migraciones
python manage.py collectstatic   # recolectar estáticos (producción)
```

## Estructura

```
config/     # proyecto Django (settings, urls, wsgi)
clicker/    # el juego: services/ (lógica) + views/ (HTTP)
accounts/   # autenticación
bank/       # bóveda de monedas por usuario
```

## Notas de producción

Con `DEBUG=False` se activan automáticamente (ver `config/settings.py`):

- Estáticos servidos por **WhiteNoise** con hash + compresión → correr
  `collectstatic` antes de deployar.
- Redirección a HTTPS, cookies seguras y HSTS.

Verificá la config de deploy con:

```bash
python manage.py check --deploy
```
