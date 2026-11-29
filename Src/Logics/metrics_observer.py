from Src.Core.abstract_observer import abstract_observer
from Src.Dtos.log_event_dto import log_event_dto

"""
Наблюдатель метрик операций (шаблон проектирования "Наблюдатель").

Одно событие от log_publisher обрабатывается многими независимыми
наблюдателями: log_observer пишет журнал в файл, metrics_observer
накапливает статистику в памяти, error_observer собирает алерты.
Издатель ничего не знает о потребителях: наблюдатель сам отбирает
нужные события и обрабатывает их по-своему
"""
class metrics_observer(abstract_observer):
    """
    Конструктор
    Args:
        capacity (int): Максимум хранимых значений по операциям
            (защита от бесконечного роста при большом числе операций)
    """
    def __init__(self, capacity: int = 1000):
        self.__total = 0
        self.__by_category = {}
        self.__by_status = {}
        self.__by_operation = {}
        self.__capacity = int(capacity) if int(capacity) > 0 else 1000

    """
    Всего полученных событий
    """
    @property
    def total(self) -> int:
        return self.__total

    """
    Количество событий с ошибкой
    """
    @property
    def errors(self) -> int:
        return self.__by_status.get("error", 0)

    """
    Получить уведомление наблюдаемого объекта:
    событие учитывается в счетчиках категории, статуса и операции
    """
    def update(self, event) -> None:
        if not isinstance(event, log_event_dto):
            return

        self.__total += 1
        self.__bump(self.__by_category, event.category.value)
        self.__bump(self.__by_status, event.status)
        self.__bump(self.__by_operation, event.operation)

    """
    Статистика по категориям (CRUD, WAREHOUSE, WEB, SETTINGS)
    """
    def by_category(self) -> dict:
        return dict(self.__by_category)

    """
    Статистика по статусам (success, error)
    """
    def by_status(self) -> dict:
        return dict(self.__by_status)

    """
    Статистика по наименованиям операций
    """
    def by_operation(self) -> dict:
        return dict(self.__by_operation)

    """
    Снимок всех метрик (для отчета и тестов)
    """
    def snapshot(self) -> dict:
        return {
            "total": self.__total,
            "categories": self.by_category(),
            "statuses": self.by_status(),
            "operations": self.by_operation()
        }

    """
    Сбросить все счетчики
    """
    def reset(self) -> None:
        self.__total = 0
        self.__by_category.clear()
        self.__by_status.clear()
        self.__by_operation.clear()

    """
    Увеличить счетчик ключа, ограничив размер словаря операций
    """
    def __bump(self, target: dict, key: str) -> None:
        if key not in target and len(target) >= self.__capacity:
            return
        target[key] = target.get(key, 0) + 1
