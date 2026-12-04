from Src.Core.abstract_observer import abstract_observer
from Src.Dtos.entity_delete_dto import entity_delete_dto
from Src.Logics.log_publisher import log_publisher
from Src.Logics.storage_manager import storage_manager
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.settings_model import settings_model

"""
Наблюдатель-шпион: накапливает события в памяти
"""
class spy_observer(abstract_observer):
    def __init__(self):
        self.events = []

    """
    Получить уведомление наблюдаемого объекта
    """
    def update(self, event) -> None:
        self.events.append(event)

"""
Создать менеджер хранилища с тестовыми данными
"""
def __create_manager():
    settings = settings_model()
    settings.first_start = True
    manager = storage_manager(settings)
    manager.build()
    return manager

"""
Найти номенклатуру по наименованию
"""
def __find_nomenclature(manager, name: str) -> nomenclature_model:
    return next(
        item for item in manager.data[storage_manager.nomenclature_key()]
        if item.name == name
    )

"""
Проверить удаление номенклатуры из состава рецепта.
Ожидается: ингредиент исключен, веса рецепта пересчитаны
"""
def test_success_remove_nomenclature_receipt_cleanup():
    # Подготовка
    manager = __create_manager()
    receipt = manager.data[storage_manager.receipt_key()][0]
    nomenclature = __find_nomenclature(manager, "Сахар")
    brutto = receipt.brutto - 80

    # Действие
    manager.remove(storage_manager.nomenclature_key(), nomenclature.unique_code)

    # Проверки
    assert all(item.name != "Сахар" for item in receipt.items)
    assert len(receipt.items) == 4
    assert receipt.brutto == brutto
    assert receipt.netto == brutto
    assert manager.find(storage_manager.nomenclature_key(), nomenclature.unique_code) is None

"""
Проверить уведомление наблюдателей после удаления номенклатуры.
Ожидается: подписанный наблюдатель получил событие удаления
"""
def test_success_notify_observers_storage_manager_remove_nomenclature():
    # Подготовка
    manager = __create_manager()
    nomenclature = __find_nomenclature(manager, "Сахар")
    observer = spy_observer()
    manager.subscribe(observer)

    # Действие
    manager.remove(storage_manager.nomenclature_key(), nomenclature.unique_code)

    # Проверки
    events = [item for item in observer.events if isinstance(item, entity_delete_dto)]
    assert len(events) == 1
    assert events[0].entity == storage_manager.nomenclature_key()
    assert events[0].model.unique_code == nomenclature.unique_code

"""
Проверить журналирование очистки рецепта.
Ожидается: событие cleanup содержит рецепт, номенклатуру и число удаленных ингредиентов
"""
def test_contains_cleanup_event_receipt_cleanup_observer():
    # Подготовка
    manager = __create_manager()
    receipt = manager.data[storage_manager.receipt_key()][0]
    nomenclature = __find_nomenclature(manager, "Сахар")
    observer = spy_observer()
    log_publisher().subscribe(observer)

    try:
        # Действие
        manager.remove(storage_manager.nomenclature_key(), nomenclature.unique_code)

        # Проверки
        events = [item for item in observer.events if item.operation == "cleanup"]
        assert len(events) == 1
        assert events[0].status == "success"
        assert events[0].entity == storage_manager.receipt_key()
        assert events[0].unique_code == receipt.unique_code
        assert events[0].details["nomenclature"] == nomenclature.name
        assert events[0].details["removed"] == 1
    finally:
        log_publisher().unsubscribe(observer)

"""
Проверить отсутствие события очистки, если номенклатуры нет в рецептах.
Ожидается: событие cleanup не создается
"""
def test_not_contains_cleanup_event_unused_nomenclature():
    # Подготовка
    manager = __create_manager()
    nomenclature = nomenclature_model()
    nomenclature.name = "Номенклатура вне рецептов"
    nomenclature.group = manager.data[storage_manager.group_key()][0]
    nomenclature.range = manager.data[storage_manager.range_key()][0]
    manager.add(storage_manager.nomenclature_key(), nomenclature)
    observer = spy_observer()
    log_publisher().subscribe(observer)

    try:
        # Действие
        manager.remove(storage_manager.nomenclature_key(), nomenclature.unique_code)

        # Проверки
        assert len([item for item in observer.events if item.operation == "cleanup"]) == 0
    finally:
        log_publisher().unsubscribe(observer)
