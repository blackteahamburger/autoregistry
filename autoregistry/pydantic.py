import warnings
from typing import TYPE_CHECKING, Any, Dict, Tuple, Type, TypeVar, Union, cast

from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field, PrivateAttr
from pydantic.fields import FieldInfo
from pydantic.version import version_short
from pydantic_core import PydanticUndefined
from typing_extensions import Unpack, dataclass_transform

from ._registry import DICT_METHODS, Registry, RegistryMeta, _ClassKeywords

_Model = TypeVar("_Model")

if TYPE_CHECKING:
    # ``type(PydanticBaseModel)`` is opaque to static type checkers (mypy
    # rejects a variable as a base class). Import the real metaclass for
    # analysis only; at runtime it is derived from the public API to avoid
    # depending on pydantic's private module layout.
    from pydantic._internal._model_construction import (
        ModelMetaclass as PydanticBaseModelMetaclass,
    )
else:
    PydanticBaseModelMetaclass = type(PydanticBaseModel)


def _update_model_field(cls, field_name, field_info):
    """Update both model_fields and __pydantic_fields__ with given FieldInfo."""
    cls.model_fields[field_name] = field_info
    if hasattr(cls, "__pydantic_fields__"):
        cls.__pydantic_fields__[field_name] = field_info


def _remove_model_field(cls, field_name):
    """Remove field from both model_fields and __pydantic_fields__."""
    cls.model_fields.pop(field_name, None)
    if hasattr(cls, "__pydantic_fields__"):
        cls.__pydantic_fields__.pop(field_name, None)


class _PydanticOptions(_ClassKeywords, ConfigDict, total=False):
    """Class keywords for registry options and Pydantic model configuration."""


# mypy only honors ``dataclass_transform`` when it is referenced by its canonical
# name, so this alias applies the transform for pyright while hiding it from mypy.
# pydantic's mypy plugin only neutralizes the transform on pydantic's own
# ``ModelMetaclass``; one visible on a subclass would override the plugin's
# constructor and reject valid calls (``validation_alias``, ``extra="allow"``, ...).
_pyright_dataclass_transform = dataclass_transform


@_pyright_dataclass_transform(
    kw_only_default=True, field_specifiers=(Field, PrivateAttr)
)
class PydanticRegistryMeta(PydanticBaseModelMetaclass, RegistryMeta):
    """Metaclass that combines Pydantic's ModelMetaclass with AutoRegistry's RegistryMeta."""

    if version_short() in {"2.8", "2.9"}:
        # These versions infer a schema title with ``model and model.__name__``.
        # An empty registry would give them the class itself instead of a string.
        def __bool__(cls) -> bool:  # noqa: N805
            return "__pydantic_core_schema__" not in vars(cls) or len(cls) > 0

    if TYPE_CHECKING:
        # Match type.__init__ so dataclass_transform does not cause Pyright
        # to synthesize a permissive __new__ for this metaclass.
        # https://github.com/microsoft/pyright/issues/12214
        def __init__(
            self,
            cls_name: str,
            bases: Tuple[type, ...],
            namespace: Dict[str, Any],
            /,
            **kwargs: Any,
        ) -> None:
            ...

        def __getitem__(
            cls: Type[_Model], key: Union[str, type, Tuple[type, ...]]  # noqa: N805
        ) -> Type[_Model]:
            ...

    else:

        def __getitem__(cls, key):  # noqa: N805
            # Metaclass subscripting precedes a model's __class_getitem__.
            if isinstance(key, str):
                return super().__getitem__(key)
            return cls.__class_getitem__(key)

    def __new__(
        mcs,  # noqa: N804
        cls_name: str,
        bases: Tuple[type, ...],
        namespace: Dict[str, Any],
        **kwargs: Unpack[_PydanticOptions],
    ) -> Type["BaseModel"]:
        """
        Clean up DICT_METHODS from Pydantic model_fields.

        Pydantic's metaclass scans for callable attributes and annotations
        to build model_fields. When it sees Registry's DICT_METHODS (keys,
        values, items, get, clear), it mistakenly treats them as field defaults.

        We remove these from model_fields after class creation UNLESS the user
        explicitly defined a field with that name (in which case we keep it
        but fix the annotation to use the user's type, not the method type).
        """
        # Pydantic creates a temporary subclass for Model[T]. Only explicit
        # subclasses should appear in the registry.
        if kwargs.get("__pydantic_generic_metadata__") is not None:
            kwargs["skip"] = True
            kwargs["name"] = cls_name

        # Save user's explicit field annotations and default values before super().__new__()
        # (RegistryMeta will wrap defaults in MethodDescriptor, so we need originals)
        if "__annotate_func__" in namespace:
            # Python 3.14+ (PEP 649): annotations are lazily evaluated via __annotate_func__
            try:
                user_annotations = namespace["__annotate_func__"](1)  # 1 = Format.VALUE
            except (NameError, TypeError):
                # NameError: annotation evaluation fails to resolve a name
                # TypeError: __annotate_func__ receives unexpected argument or has call issues
                user_annotations = {}
        else:
            # Python < 3.14: annotations stored directly in namespace
            user_annotations = namespace.get("__annotations__", {})
        user_defaults = {
            name: namespace[name]
            for name in DICT_METHODS
            if name in namespace and not callable(namespace[name])
        }

        # Suppress Pydantic's warnings about DICT_METHODS shadowing parent attributes
        with warnings.catch_warnings():
            for method_name in DICT_METHODS:
                warnings.filterwarnings(
                    "ignore",
                    message=rf'Field name "{method_name}" .* shadows an attribute in parent',
                    category=UserWarning,
                )
            # Call parent metaclasses (Pydantic and Registry)
            cls = cast(
                Type["BaseModel"],
                super().__new__(mcs, cls_name, bases, namespace, **kwargs),
            )

        if not hasattr(cls, "model_fields"):  # pragma: no cover
            # Defensive: model_fields always exists in Pydantic v2
            return cls

        # Clean up DICT_METHODS in model_fields
        for method_name in DICT_METHODS:
            if method_name not in cls.model_fields:
                continue

            if method_name in user_annotations:
                # User-defined field: recreate with correct type and default
                field_info = FieldInfo(
                    annotation=user_annotations[method_name],
                    default=user_defaults.get(method_name, PydanticUndefined),
                )
                _update_model_field(cls, method_name, field_info)
            else:
                # Not user-defined
                _remove_model_field(cls, method_name)

        # Rebuild Pydantic's core schema with corrected fields
        if hasattr(cls, "model_rebuild"):
            cls.model_rebuild(force=True)

        return cls

    if TYPE_CHECKING:
        # Returning Any here would hide constructor checks for model fields.
        def __call__(
            cls: Type[_Model], *args: Any, **kwargs: Any  # noqa: N805
        ) -> _Model:
            ...

    else:

        def __call__(cls, *args, **kwargs):  # noqa: N805
            """Create an instance and ensure Registry methods stay at class level.

            With proper field cleanup in __new__, DICT_METHODS should only appear in
            instance __dict__ if the user explicitly defined them as fields. We only
            remove DICT_METHODS that are callable (actual methods that leaked through),
            not user field values.
            """
            instance = super().__call__(*args, **kwargs)

            # Remove any DICT_METHODS that are callable (methods that leaked through)
            # Keep DICT_METHODS that are user-defined field values (not callable)
            for method_name in DICT_METHODS:
                value = instance.__dict__.get(method_name)
                if value is not None and callable(value):  # pragma: no cover
                    # Safety net: __new__ should prevent this, but we double-check
                    instance.__dict__.pop(method_name, None)

            return instance


class BaseModel(
    PydanticBaseModel,
    Registry,
    metaclass=PydanticRegistryMeta,
    base=True,  # type: ignore[call-arg]
):
    """Base class combining Pydantic's BaseModel with AutoRegistry."""

    if TYPE_CHECKING:
        # The metaclass's ``dataclass_transform`` would otherwise synthesize a
        # field-less ``__init__`` here, rejecting ``super().__init__(**data)``
        # calls from subclasses that define their own ``__init__``.
        def __init__(self, /, **data: Any) -> None:
            ...


# Remove DICT_METHODS from autoregistry's BaseModel's annotations and model_fields.
# Pydantic's metaclass has already processed BaseModel and baked DICT_METHODS
# into model_fields, so we need to clean up both places to prevent them from
# being inherited by subclasses as fields.
if hasattr(BaseModel, "__annotations__"):
    for method_name in DICT_METHODS:
        BaseModel.__annotations__.pop(method_name, None)

if hasattr(BaseModel, "model_fields"):
    for method_name in DICT_METHODS:
        BaseModel.model_fields.pop(method_name, None)


__all__ = ["PydanticRegistryMeta", "BaseModel"]
