from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/data/bundle")
def bundle(request: Request):
    s = request.app.state.store
    return {
        "nodes": list(s.nodes.values()), "edges": s.edges, "pois": list(s.pois.values()),
        "professors": list(s.professors.values()), "courses": s.courses,
    }
