from Src.Core.abstract_manager import abstract_manager
from Src.Core.abstract_subject import abstract_subject
from Src.Dtos.entity_delete_dto import entity_delete_dto
from Src.Models.range_model import range_model
from Src.Models.group_model import group_model
from Src.Models.storage_model import storage_model
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.settings_model import settings_model
from Src.Core.validator import validator, operation_exception, argument_exception, conflict_exception
from Src.Models.ingredient_model import ingredient_model
from Src.Models.receipt_model import receipt_model
from Src.Core.abstract_model import abstact_model
from Src.Services.registry_service import registry_service
from Src.Services.reference_service import reference_service
from Src.Dtos.log_category_enum import log_category_enum
from Src.Logics.log_publisher import log_publisher

"""
Реализация менеджера для управления и кеширования доменных сущностей.
Менеджер является наблюдаемым объектом: после удаления номенклатуры
он уведомляет подписанных наблюдателей для постобработки данных
"""
class storage_manager(abstract_manager, abstract_subject):
    # Набор данных
    __data = {}
    # Текущие настройки
    __settings:settings_model = None

    @staticmethod
    def range_key():
        """
        Единица измерений
        """
        return "range_model"
    

    @staticmethod
    def group_key():
        """
        Категория
        """
        return "group_model"
    
    @staticmethod
    def storage_key():
        """
        Склад
        """
        return "storage_model"

    @staticmethod
    def nomenclature_key():
        """
        Номенклатура
        """
        return "nomenclature_model"

    @staticmethod
    def receipt_key():
        """
        Рецепты
        """
        return "receipt_model"


    @staticmethod
    def domains() -> dict:
        """
        Возвращает словарь всех доступных ключей и их описаний.
        Ключ — значение, возвращаемое методом (например, "nomenclature_model").
        Значение — описание из docstring метода (например, "Номенклатура").
        """
        result = {}
        
        # Получаем список имен всех статических методов, заканчивающихся на '_key'
        method_names = [
            name for name in dir(storage_manager) 
            if callable(getattr(storage_manager, name)) and name.endswith('_key')
        ]

        for method_name in method_names:
            # Получаем сам объект метода
            method = getattr(storage_manager, method_name)
            
            # Получаем значение ключа (например, "nomenclature_model")
            key_value = method()
            
            # Получаем описание из документации (первая строка docstring)
            docstring = method.__doc__
            description = docstring.strip().split('\n')[0] if docstring else method_name
            
            result[key_value] = description
            
        return result


    @staticmethod
    def warehouse_keys() -> list:
        """
        Ключи коллекций, относящиеся к складскому учету.
        Операции над этими сущностями логируются как складские
        (категория WAREHOUSE) и как CRUD операции
        """
        return [
            storage_manager.range_key(),
            storage_manager.group_key(),
            storage_manager.storage_key(),
            storage_manager.nomenclature_key()
        ]


    """
    Получить набор данных
    """
    @property
    def data(self):
        return self.__data


    """
    Получить реестр всех хранимых сущностей (код -> модель).
    Используется при десериализации запросов для разрешения ссылок
    на существующие сущности
    """
    def registry(self) -> dict:
        return registry_service.build(self.__data)


    """
    Найти сущность по ключу коллекции и уникальному коду.
    Возвращает None, если сущность не найдена
    """
    def find(self, key: str, unique_code: str):
        self.__check_collection(key)
        items = self.__data[ key ]
        return next((item for item in items if item.unique_code == unique_code), None)


    """
    Добавить новую сущность в коллекцию.
    Проверяется корректность типа и уникальность кода.
    Успешное добавление и ошибка фиксируются в журнале операций
    """
    def add(self, key: str, model: abstact_model) -> None:
        unique_code = model.unique_code if isinstance(model, abstact_model) else ""

        try:
            self.__check_collection(key)

            if not isinstance(model, abstact_model):
                raise argument_exception("Ожидается доменная модель!")
            if type(model).__name__ != key:
                raise argument_exception(f"Ожидается тип сущности {key}, получен {type(model).__name__}!")
            if self.find(key, model.unique_code) is not None:
                raise conflict_exception(f"Сущность {key} с кодом {model.unique_code} уже существует!")

            self.__data[ key ].append(model)
        except (argument_exception, operation_exception) as ex:
            self.__log("create", key, unique_code, str(ex), status="error")
            raise

        self.__log("create", key, unique_code, "Сущность создана", {
            "name": str(getattr(model, "name", ""))
        })


    """
    Обновить сущность в коллекции.
    Изменяются только переданные поля (fields).
    Код (unique_code) можно менять только если сущность ни с кем не связана.
    Успешное изменение и ошибка фиксируются в журнале операций
    """
    def update(self, key: str, unique_code: str, model: abstact_model, fields: list, new_code: str = None) -> abstact_model:
        try:
            target = self.find(key, unique_code)
            if target is None:
                raise operation_exception(f"Сущность {key} с кодом {unique_code} не найдена!")

            if not isinstance(model, abstact_model):
                raise argument_exception("Ожидается доменная модель!")

            # Проверка ссылочной целостности при изменении кода
            if new_code is not None and new_code != unique_code:
                references = self.references(target)
                if len(references) > 0:
                    raise conflict_exception(
                        f"Запрещено менять код сущности {key}: она связана с другими доменными сущностями!"
                    )
                if self.find(key, new_code) is not None:
                    raise conflict_exception(f"Код {new_code} уже используется в коллекции {key}!")

            for field in fields:
                if field == "unique_code":
                    continue

                descriptor = getattr(type(target), field, None)
                if isinstance(descriptor, property) and descriptor.fset is not None:
                    setattr(target, field, getattr(model, field))

            if new_code is not None:
                target.unique_code = new_code
        except (argument_exception, operation_exception) as ex:
            self.__log("update", key, unique_code, str(ex), status="error")
            raise

        self.__log("update", key, target.unique_code, "Сущность изменена", {
            "fields": list(fields) if isinstance(fields, list) else [],
            "code_changed": new_code is not None and new_code != unique_code
        })

        return target


    """
    Удалить сущность из коллекции.
    Удаление запрещено, если на сущность ссылаются другие доменные сущности.
    После удаления номенклатуры наблюдатели выполняют постобработку:
    исключают номенклатуру из состава рецептов
    Успешное удаление и ошибка фиксируются в журнале операций
    """
    def remove(self, key: str, unique_code: str) -> None:
        try:
            target = self.find(key, unique_code)
            if target is None:
                raise operation_exception(f"Сущность {key} с кодом {unique_code} не найдена!")

            references = self.references(target)
            if len(references) > 0:
                linked = ", ".join([f"{item['entity']}({item['unique_code']})" for item in references])
                raise conflict_exception(
                    f"Невозможно удалить сущность {key}: на нее ссылаются {linked}!"
                )

            self.__data[ key ].remove(target)
        except (argument_exception, operation_exception) as ex:
            self.__log("delete", key, unique_code, str(ex), status="error")
            raise

        self.__log("delete", key, unique_code, "Сущность удалена", {
            "name": str(getattr(target, "name", ""))
        })

        if key == storage_manager.nomenclature_key():
            self.notify(entity_delete_dto(key, target))


    """
    Найти все сущности хранилища, которые ссылаются на указанную.
    Проверяются свойства-модели, списки и вложенные структуры
    """
    def references(self, target: abstact_model) -> list:
        return reference_service.find(self.__data, target)


    """
    Зафиксировать операцию над данными в журнале.
    Операции со складскими сущностями относятся к категории WAREHOUSE,
    остальные - к категории CRUD. Любая операция с данными является CRUD,
    поэтому категория CRUD добавляется в группы события
    """
    def __log(self, operation: str, key: str, unique_code: str, message: str,
              details: dict = None, status: str = "success") -> None:
        publisher = log_publisher()

        if key in storage_manager.warehouse_keys():
            publisher.warehouse(
                operation, entity=key, unique_code=unique_code,
                message=message, status=status, details=details,
                groups=[log_category_enum.CRUD]
            )
        else:
            publisher.crud(
                operation, entity=key, unique_code=unique_code,
                message=message, status=status, details=details
            )


    """
    Проверить, что ключ коллекции существует
    """
    def __check_collection(self, key: str) -> None:
        if not isinstance(key, str) or key not in self.__data:
            raise operation_exception(f"Неизвестная доменная сущность {key}!")



    """
    Конструктор
    """
    def __init__(self, settings:settings_model):
        validator.validate(settings, settings_model)
        self.__settings = settings
        
        keys = storage_manager.domains().keys()
        for key in keys:
            self.__data[ key ] = []

        from Src.Logics.receipt_cleanup_observer import receipt_cleanup_observer
        self.subscribe(receipt_cleanup_observer(self))

    """
    Генерация данных
    """        
    def build(self):

        if self.__settings.first_start == False or self.is_loaded == True:
            return False
        
        # Единицы измерения
        range_killogramm = range_model.create_killogramm()

        range_item = range_model()
        range_item.name = "Штуки"

        self.data[ storage_manager.range_key() ] = [range_killogramm.base, range_killogramm, range_item]

        # Группы: владелец и дочерняя группа
        group = group_model.create_default_group()

        group_owner = group_model()
        group_owner.name = "Продукты"
        group.parent = group_owner

        self.data[ storage_manager.group_key() ] = [group_owner, group]

        # Склады
        storage = storage_model()
        storage.name = "Основной склад"
        storage.address = "Иркутск, ул. Высокого Полета, д.100"

        self.data[ storage_manager.storage_key() ] = [storage]

        # Номенклатура
        nomenclature_flour = nomenclature_model()
        nomenclature_flour.name = "Пшеничная мука"
        nomenclature_flour.group = group
        nomenclature_flour.range = range_killogramm

        nomenclature_sugar = nomenclature_model()
        nomenclature_sugar.name = "Сахар"
        nomenclature_sugar.group = group
        nomenclature_sugar.range = range_killogramm

        nomenclature_oil = nomenclature_model()
        nomenclature_oil.name = "Сливочное масло"
        nomenclature_oil.group = group
        nomenclature_oil.range = range_killogramm

        nomenclature_egg = nomenclature_model()
        nomenclature_egg.name = "Яйцо (шт)"
        nomenclature_egg.group = group
        nomenclature_egg.range = range_item

        nomenclature_vanilin = nomenclature_model()
        nomenclature_vanilin.name = "Ванилин"
        nomenclature_vanilin.group = group
        nomenclature_vanilin.range = range_killogramm.base

        self.data[ storage_manager.nomenclature_key() ] = [nomenclature_flour, nomenclature_sugar, nomenclature_oil, nomenclature_egg, nomenclature_vanilin]

        # Создание рецепта "Вафли хрустящие в вафельнице" (10 порций)
        receipt = receipt_model()

        # Ингредиент 1: Пшеничная мука (100 гр)
        ingredient_flour = ingredient_model()
        ingredient_flour.name = "Пшеничная мука"
        ingredient_flour.group = group
        ingredient_flour.range = range_killogramm
        ingredient_flour.brutto = 100
        ingredient_flour.netto = 100
        receipt.add(ingredient_flour)

        # Ингредиент 2: Сахар (80 гр)
        ingredient_sugar = ingredient_model()
        ingredient_sugar.name = "Сахар"
        ingredient_sugar.group = group
        ingredient_sugar.range = range_killogramm
        ingredient_sugar.brutto = 80
        ingredient_sugar.netto = 80
        receipt.add(ingredient_sugar)

        # Ингредиент 3: Сливочное масло (70 гр)
        ingredient_butter = ingredient_model()
        ingredient_butter.name = "Сливочное масло"
        ingredient_butter.group = group
        ingredient_butter.range = range_killogramm
        ingredient_butter.brutto = 70
        ingredient_butter.netto = 70
        receipt.add(ingredient_butter)

        # Ингредиент 4: Яйца (1 шт)
        ingredient_egg = ingredient_model()
        ingredient_egg.name = "Яйца"
        ingredient_egg.group = group
        ingredient_egg.range = range_item
        ingredient_egg.brutto = 1
        ingredient_egg.netto = 1
        receipt.add(ingredient_egg)

        # Ингредиент 5: Ванилин (5 гр)
        ingredient_vanilin = ingredient_model()
        ingredient_vanilin.name = "Ванилин"
        ingredient_vanilin.group = group
        ingredient_vanilin.range = range_killogramm.base
        ingredient_vanilin.brutto = 5
        ingredient_vanilin.netto = 5
        receipt.add(ingredient_vanilin)

        # Сохранение рецепта в кеш
        self.data[ storage_manager.receipt_key() ] = [receipt]

        return True

    

        




