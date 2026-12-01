from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.compartido.chrome import NavegadoresOcupados
from app.core import config
from app.core import rutas as rutas_core
from app.core.openapi import API_DESCRIPTION, instalar_openapi, tags_metadata
from app.core.seguridad import BasicAuthMiddleware, exigir_configuracion, requiere_api_key
from app.procesos.mtc import rutas as rutas_mtc
from app.procesos.soat import rutas as rutas_soat
from app.procesos.sunarp import rutas as rutas_sunarp
from app.procesos.sunarp.pool import cerrar_pool

exigir_configuracion()

app = FastAPI(
    title="Api Scrappers IAUTOS",
    description=API_DESCRIPTION,
    version="1.2.0",
    contact={
        "name": "IAUTOS",
        "url": "https://next.iautos.pe",
    },
    license_info={
        "name": "Uso privado — IAUTOS",
    },
    servers=[
        {"url": "http://localhost:8000", "description": "Local (desarrollo)"},
        {"url": "http://200.234.233.170:8000", "description": "Producción"},
    ],
    openapi_tags=tags_metadata,
    docs_url="/docs",
    redoc_url="/redoc",
)

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

app.add_middleware(BasicAuthMiddleware)

instalar_openapi(app)

# el orden de include_router es el orden de las rutas en el OpenAPI y en /docs
app.include_router(rutas_core.router)
app.include_router(rutas_soat.router, dependencies=[Depends(requiere_api_key)])
app.include_router(rutas_mtc.router, dependencies=[Depends(requiere_api_key)])
app.include_router(rutas_sunarp.router, dependencies=[Depends(requiere_api_key)])


@app.exception_handler(NavegadoresOcupados)
def navegadores_ocupados(request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)}, headers={"Retry-After": "30"})


@app.on_event("shutdown")
def shutdown():
    cerrar_pool()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)
