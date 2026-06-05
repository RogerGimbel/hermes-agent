from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


def _load_with_yaml_and_plugin(yaml_dict: dict, *, connected: bool = True):
    from gateway.config import load_gateway_config

    fake_home = Path("/tmp/fake_hermes_home_explicit_disable")
    fake_entry = SimpleNamespace(
        name="discord",
        check_fn=lambda: True,
        is_connected=lambda _cfg: connected,
        env_enablement_fn=None,
    )
    fake_registry = SimpleNamespace(plugin_entries=lambda: [fake_entry], all_entries=lambda: [])

    def fake_exists(self):
        return str(self).endswith("config.yaml")

    with patch("gateway.config.get_hermes_home", return_value=fake_home), \
         patch.object(Path, "exists", fake_exists), \
         patch("builtins.open", create=True) as mock_file, \
         patch("hermes_cli.plugins.discover_plugins", lambda: None), \
         patch("gateway.platform_registry.platform_registry", fake_registry):
        mock_file.return_value.__enter__ = lambda s: s
        mock_file.return_value.__exit__ = MagicMock(return_value=False)
        with patch("yaml.safe_load", return_value=yaml_dict):
            return load_gateway_config()


def test_plugin_auto_enable_respects_explicit_platform_disable():
    from gateway.config import Platform

    cfg = _load_with_yaml_and_plugin({"platforms": {"discord": {"enabled": False}}})

    assert cfg.platforms[Platform.DISCORD].enabled is False


def test_plugin_auto_enable_still_enables_when_not_explicitly_disabled():
    from gateway.config import Platform

    cfg = _load_with_yaml_and_plugin({})

    assert cfg.platforms[Platform.DISCORD].enabled is True
