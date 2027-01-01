"""Protection belongs to one registration and all its names."""

import pytest

from autoregistry import KeyCollisionError, Registry, RegistryDecorator, RegistryError


def test_protected_aliases_and_independent_registrations():
    registry = RegistryDecorator(overwrite=True)

    @registry(name="Main", aliases=["Alias"], removable=False, replaceable=False)
    def handler():
        pass

    registry(handler, name="plugin", aliases=["other"])
    for key in ("main", "ALIAS"):
        with pytest.raises(RegistryError):
            registry.unregister(key)
        with pytest.raises(KeyCollisionError):
            registry[key] = object()

    with pytest.raises(RegistryError):
        registry.clear()
    assert list(registry) == ["main", "alias", "plugin", "other"]
    registry.unregister("other")
    assert list(registry) == ["main", "alias"]
    assert registry["main"] is registry["alias"] is handler


def test_protection_follows_only_the_names_taken_over():
    registry = RegistryDecorator(overwrite=True)
    registry(1, name="old", aliases=["shared"])
    registry(2, name="new", aliases=["shared"], removable=False, replaceable=False)
    registry.unregister("old")
    with pytest.raises(RegistryError):
        registry.unregister("shared")
    assert registry["shared"] == registry["new"] == 2


def test_protection_respects_parent_keys_and_is_not_inherited():
    class Left(Registry, key_attribute="code", case_sensitive=True):
        pass

    class Right(Registry, key_attribute="label"):
        pass

    class Builtin(Left, Right, removable=False, replaceable=False):
        code = "A"
        label = "B"

    class Plugin(Builtin):
        code = "C"
        label = "D"

    with pytest.raises(KeyError):
        Left.unregister("a")
    with pytest.raises(RegistryError):
        Left.unregister("A")
    with pytest.raises(RegistryError):
        Right.unregister("b")
    Left.unregister("C")
    Right.unregister("D")
    assert Left["A"] is Right["B"] is Builtin


def test_collision_in_ancestor_leaves_descendant_unchanged():
    class Root(Registry, overwrite=True):
        pass

    class Builtin(Root, aliases=["taken"], removable=False, replaceable=False):
        pass

    class Parent(Root):
        pass

    with pytest.raises(KeyCollisionError):

        class Plugin(Parent, aliases=["taken"]):
            pass

    assert not Parent
    assert "plugin" not in Root
    assert Root["taken"] is Builtin


@pytest.mark.parametrize("removable,replaceable", [(False, True), (True, False)])
def test_module_discovery_rejects_entry_options_before_registration(
    removable, replaceable
):
    import fake_module

    registry = RegistryDecorator()
    with pytest.raises(RegistryError):
        registry(fake_module, removable=removable, replaceable=replaceable)
    assert not registry


def test_replacement_cannot_release_a_reserved_key_through_a_new_alias():
    registry = RegistryDecorator(overwrite=True)
    registry(1, name="old", aliases="reserved", removable=False)
    registry(2, name="new", aliases="reserved")
    registry["old"] = 3

    for key in ("old", "new", "reserved"):
        with pytest.raises(RegistryError):
            registry.unregister(key)
    assert registry["old"] == 3
    assert registry["reserved"] == registry["new"] == 2


@pytest.mark.parametrize("clear", [False, True])
def test_removal_frees_non_replaceable_keys(clear):
    registry = RegistryDecorator(overwrite=True)
    registry(1, name="first", aliases="alias", replaceable=False)
    with pytest.raises(KeyCollisionError):
        registry["alias"] = 2
    if clear:
        registry.clear()
    else:
        registry.unregister("alias")
    registry(3, name="first", aliases="alias")
    registry["alias"] = 4
    assert registry["first"] == 3
    assert registry["alias"] == 4
