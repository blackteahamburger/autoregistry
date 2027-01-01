"""Check configuration keywords and reusable option dictionaries with Pyright."""

from typing_extensions import Self, assert_type

from autoregistry import Registry, RegistryDecorator, RegistryMeta
from autoregistry.config import (
    ClassOptions,
    DecoratorOptions,
    RegistryConfig,
)

decorator: DecoratorOptions = {"recursive": False, "split_keys": False}
RegistryDecorator(**decorator)
Registry(**decorator)
RegistryDecorator(key_attribute="name")  # pyright: ignore
RegistryDecorator(split_keys="no")  # pyright: ignore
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


class Plugin(Registry, removable=False, replaceable=False, **options):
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


class BadOption(Registry, split_key=True):  # pyright: ignore
    pass


class MetaBase(metaclass=RegistryMeta, register_self=True, redirect=False):
    pass


class BadMeta(metaclass=RegistryMeta, aliases=1):  # pyright: ignore
    pass


class InvalidRemoval(Registry, removable="no"):  # pyright: ignore
    pass


class InvalidReplacement(Registry, replaceable=1):  # pyright: ignore
    pass
