from collections import deque
from Src.Core.abstract_observer import abstract_observer
from Src.Dtos.log_event_dto import log_event_dto

"""
Наблюдатель ошибок операций (шаблон проектирования "Наблюдатель").

Второй независимый обработчик событий log_publisher: реагирует только
на события со статусом error и накапливает их в кольцевом буфере
алертов. Заготовка под канал уведомлений (почта, webhook): издатель
не меняется при добавлении нового способа обработки ошибок
"""
class error_observer(abstract_observer):
    """
    Конструктор
    Args:
        buffer_size (int): Размер кольцевого буфера алертов в памяти
    """
    def __init__(self, buffer_size: int = 100):
        self.__alerts = deque(maxlen=int(buffer_size) if int(buffer_size) > 0 else 100)

    """
    Количество накопленных алертов
    """
    @property
    def count(self) -> int:
        return len(self.__alerts)

    """
    Последний алерт (None, если ошибок не было)
    """
    @property
    def last(self):
        return self.__alerts[-1] if len(self.__alerts) > 0 else None

    """
    Получить уведомление наблюдаемого объекта:
    в буфер попадают только события со статусом error
    """
    def update(self, event) -> None:
        if not isinstance(event, log_event_dto):
            return
        if event.status != "error":
            return

        self.__alerts.append(event)

    """
    Список накопленных алертов (события с ошибкой)
    """
    def alerts(self) -> list:
        return list(self.__alerts)

    """
    Очистить буфер алертов
    """
    def clear(self) -> None:
        self.__alerts.clear()
