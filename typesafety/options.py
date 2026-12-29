"""Check configuration keywords and reusable option dictionaries with Pyright."""

from typing import Self, assert_type

from autoregistry import Registry, RegistryDecorator, RegistryMeta, TypedRegistry
from autoregistry.config import (
    ClassOptions,
    DecoratorOptions,
    EntryOptions,
    RegistryConfig,
)

entries: EntryOptions = {"case_sensitive": True, "transform": str.lower}
TypedRegistry[int](**entries)
TypedRegistry[int](transform=lambda name: name.upper(), overwrite=True)
TypedRegistry[int](flat_keys=True)  # pyright: ignore
TypedRegistry[int](recursive=True)  # pyright: ignore
TypedRegistry[int](key_attribute="id")  # pyright: ignore
TypedRegistry[int](prefix=1)  # pyright: ignore
TypedRegistry[int](transform=len)  # pyright: ignore

decorator: DecoratorOptions = {"recursive": False, "flat_keys": True}
RegistryDecorator(**decorator)
Registry(**decorator)
RegistryDecorator(redirect=False)  # pyright: ignore
RegistryDecorator(case_sensitive="no")  # pyright: ignore
RegistryDecorator(register_self=True)  # pyright: ignore
RegistryDecorator(case_sensitve=True)  # pyright: ignore

options: ClassOptions = {"key_attribute": "code", "case_sensitive": False}
config = RegistryConfig(**options)
config.update({"transform": None})
config.update({"case_sensitve": False})  # pyright: ignore
config.update({"suffix": 123})  # pyright: ignore
assert_type(config.asdict(), ClassOptions)


class Plugin(Registry, **options):
    pass


class Parent(Registry, name="one", aliases=["two"], skip=True, base=True):
    def __init__(self, code: int) -> None:
        self.code = code


assert_type(Parent(code=1), Parent)


class CustomNew(Registry):
    def __new__(cls, code: int, *, label: str) -> Self:
        return super().__new__(cls)


assert_type(CustomNew(1, label="a"), CustomNew)
CustomNew("1", label="a")  # pyright: ignore
RegistryMeta.__new__(
    RegistryMeta, "Child", (Parent,), {}, "child", ["alias"], False, False
)


class BadValue(Registry, recursive="no"):  # pyright: ignore
    pass


class BadOption(Registry, flat_key=True):  # pyright: ignore
    pass


class MetaBase(metaclass=RegistryMeta, register_self=True, redirect=False):
    pass


class BadMeta(metaclass=RegistryMeta, aliases=1):  # pyright: ignore
    pass
