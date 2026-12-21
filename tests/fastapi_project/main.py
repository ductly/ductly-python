from fastapi import FastAPI

from ductly.fastapi import Ductly, public_url

app = FastAPI()
Ductly(app)


@app.get("/")
def root() -> dict[str, str | None]:
    return {"public_url": public_url()}
