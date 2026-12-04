from Src.Core.abstract_model import abstact_model
from Src.Core.validator import argument_exception

"""
Dto события удаления доменной сущности.
Передается наблюдателям после успешного удаления сущности из хранилища
"""
class entity_delete_dto:
    # Ключ коллекции, из которой удалена сущность
    __entity: str = ""
    # Удаленная доменная модель
    __model: abstact_model = None

    """
    Конструктор
    Args:
        entity (str): Ключ коллекции доменных сущностей
        model (abstact_model): Удаленная доменная модель
    """
    def __init__(self, entity: str, model: abstact_model):
        if not isinstance(entity, str) or entity.strip() == "":
            raise argument_exception("Не указан ключ доменной сущности!")
        if not isinstance(model, abstact_model):
            raise argument_exception("Ожидается удаленная доменная модель!")

        self.__entity = entity.strip()
        self.__model = model

    """
    Ключ коллекции, из которой удалена сущность
    """
    @property
    def entity(self) -> str:
        return self.__entity

    """
    Удаленная доменная модель
    """
    @property
    def model(self) -> abstact_model:
        return self.__model
