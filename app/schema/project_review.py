from pydantic import BaseModel, HttpUrl


class SubmitProjectRequest(BaseModel):
    project_id: int
    github_url: HttpUrl


class AnalyzeProjectRequest(BaseModel):
    project_id: int
    github_url: HttpUrl


class ReviewProjectRequest(BaseModel):
    project_id: int
    github_url: HttpUrl