from Src.Core.abstract_observer import abstract_observer
from Src.Dtos.entity_delete_dto import entity_delete_dto
from Src.Models.ingredient_model import ingredient_model
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.receipt_model import receipt_model
from Src.Logics.log_publisher import log_publisher

"""
Наблюдатель удаления номенклатуры (шаблон проектирования "Наблюдатель").

После удаления номенклатуры проверяет состав каждого рецепта и исключает
из него ингредиенты удаленной номенклатуры. Каждая очистка рецепта
фиксируется в журнале операций отдельным событием cleanup
"""
class receipt_cleanup_observer(abstract_observer):
    """
    Конструктор
    Args:
        manager (storage_manager): Хранилище доменных сущностей
    """
    def __init__(self, manager):
        self.__manager = manager

    """
    Получить уведомление об удалении сущности.
    Обрабатывается только удаление номенклатуры
    """
    def update(self, event) -> None:
        if not isinstance(event, entity_delete_dto):
            return
        if not isinstance(event.model, nomenclature_model):
            return

        from Src.Logics.storage_manager import storage_manager
        if event.entity != storage_manager.nomenclature_key():
            return

        self.__cleanup(event.model)

    """
    Исключить номенклатуру из состава всех рецептов
    """
    def __cleanup(self, nomenclature: nomenclature_model) -> None:
        from Src.Logics.storage_manager import storage_manager

        recipes = self.__manager.data.get(storage_manager.receipt_key(), [])
        for recipe in recipes:
            if not isinstance(recipe, receipt_model):
                continue

            try:
                removed = self.__remove(recipe, nomenclature)
                if len(removed) > 0:
                    self.__log(recipe, nomenclature, removed)
            except Exception as ex:
                self.__log_error(recipe, nomenclature, ex)

    """
    Удалить из рецепта ингредиенты указанной номенклатуры.
    Возвращает список удаленных ингредиентов
    """
    def __remove(self, recipe: receipt_model, nomenclature: nomenclature_model) -> list:
        removed = []
        remains = []

        for ingredient in recipe.items:
            if self.__is_same(ingredient, nomenclature):
                removed.append(ingredient)
            else:
                remains.append(ingredient)

        if len(removed) > 0:
            recipe.items = remains

        return removed

    """
    Проверить, соответствует ли ингредиент удаляемой номенклатуре.
    Сравниваются уникальные коды, а при их различии - наименования
    """
    def __is_same(self, ingredient, nomenclature: nomenclature_model) -> bool:
        if not isinstance(ingredient, ingredient_model):
            return False
        if ingredient.unique_code == nomenclature.unique_code:
            return True

        ingredient_name = ingredient.name.strip().casefold()
        nomenclature_name = nomenclature.name.strip().casefold()
        return ingredient_name != "" and ingredient_name == nomenclature_name

    """
    Зафиксировать очистку рецепта в журнале операций
    """
    def __log(self, recipe: receipt_model, nomenclature: nomenclature_model, removed: list) -> None:
        from Src.Logics.storage_manager import storage_manager

        recipe_name = recipe.name.strip() if recipe.name.strip() != "" else recipe.unique_code
        log_publisher().crud(
            "cleanup",
            entity=storage_manager.receipt_key(),
            unique_code=recipe.unique_code,
            message=f"Из состава рецепта '{recipe_name}' удалена номенклатура '{nomenclature.name}'",
            details={
                "recipe": recipe_name,
                "nomenclature": nomenclature.name,
                "nomenclature_code": nomenclature.unique_code,
                "removed": len(removed),
                "ingredients": [
                    {"name": item.name, "unique_code": item.unique_code}
                    for item in removed
                ],
                "brutto": recipe.brutto,
                "netto": recipe.netto
            }
        )

    """
    Зафиксировать ошибку очистки рецепта в журнале операций
    """
    def __log_error(self, recipe: receipt_model, nomenclature: nomenclature_model, error: Exception) -> None:
        from Src.Logics.storage_manager import storage_manager

        log_publisher().crud(
            "cleanup",
            entity=storage_manager.receipt_key(),
            unique_code=recipe.unique_code,
            message=f"Ошибка очистки рецепта '{recipe.name}': {error}",
            status="error",
            details={
                "recipe": recipe.name,
                "nomenclature": nomenclature.name,
                "nomenclature_code": nomenclature.unique_code
            }
        )
