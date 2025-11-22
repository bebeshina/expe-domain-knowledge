from pydantic import BaseModel

# @todo create other ontology components
class Class(BaseModel):
    label: str
    members: list

class Property(BaseModel):
    domain: str # create class concept
    range: str
    property: str


class BlankNode(BaseModel):
    # blanc node description as text
    intersection: bool
    conjunction : bool

class Translation(BaseModel):
    content: str
    translation: str
    def __init__(self, content=None, translation=None) -> None:
        super(Translation, self).__init__(content=content, translation=translation)


class SimpleTranslation(BaseModel):
    translation: str


class SimpleSumup(BaseModel):
    sumup: str