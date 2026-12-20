"""Portable, offline model access registry. Python 3.10+ and PyYAML."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

import yaml


_credential_spec = importlib.util.spec_from_file_location("model_access_credentials", Path(__file__).with_name("credential_io.py"))
_credential_module = importlib.util.module_from_spec(_credential_spec)
_credential_spec.loader.exec_module(_credential_module)
read_credential = _credential_module.read_credential


def registry_path(explicit=None):
    return Path(explicit or os.environ.get("MODEL_ACCESS_REGISTRY") or Path.home() / ".config/model-access").expanduser().resolve()


class ConfigError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ConfigError(message)


def keys(value, allowed, required=(), where="configuration"):
    require(isinstance(value, dict), f"{where}: expected an object")
    require(not (set(value) - set(allowed)), f"{where}: unknown fields {sorted(set(value) - set(allowed))}")
    require(not (set(required) - set(value)), f"{where}: missing fields {sorted(set(required) - set(value))}")


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value), "Invalid identifier")
    return value


def env_name(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value), "Invalid environment variable name")
    return value


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    out = {}
    for key_node, val_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        require(isinstance(key, str), "Configuration keys must be strings")
        require(key not in out, f"Duplicate configuration key: {key}")
        out[key] = loader.construct_object(val_node, deep=deep)
    return out


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def read_config(path):
    try:
        value = yaml.load(Path(path).read_text(), Loader=UniqueLoader)
        json.dumps(value, allow_nan=False)  # no YAML-only types / non-finite numbers
        return value
    except (yaml.YAMLError, TypeError, ValueError) as error:
        if isinstance(error, ConfigError):
            raise
        raise ConfigError(f"Invalid YAML/JSON: {path}") from None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe_parameters(value):
    require(isinstance(value, dict), "parameters must be an object")
    reserved = {"model", "messages", "api_key", "credential", "authorization", "base_url", "api_base", "endpoint", "password", "access_token"}
    def walk(obj):
        if isinstance(obj, dict):
            require(not (set(k.lower() for k in obj) & reserved), "parameters may not contain credentials, endpoints or reserved request fields")
            for item in obj.values():
                walk(item)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)
    walk(value)


class Registry:
    def __init__(self, root=None):
        self.root = registry_path(root)
        provider_path = self.root / "providers.yaml"
        providers = read_config(provider_path)
        keys(providers, {"schema_version", "accesses"}, {"schema_version", "accesses"})
        require(providers["schema_version"] == 1, "Unsupported registry schema")
        self.accesses = providers["accesses"]
        require(isinstance(self.accesses, dict) and self.accesses, "Empty accesses")
        for name, access in self.accesses.items():
            identifier(name)
            keys(access, {"provider", "kind", "endpoint", "protocol", "credential", "runtime", "account_profile"}, {"provider", "kind"}, f"access {name}")
            identifier(access["provider"])
            if access["kind"] == "api":
                keys(access, {"provider", "kind", "endpoint", "protocol", "credential"}, {"endpoint", "protocol", "credential"}, f"access {name}")
                require(access["protocol"] in {"openai-chat-completions", "openai-responses", "anthropic-messages"}, "Unsupported API protocol")
                require(isinstance(access["endpoint"], str), "endpoint must be a URL")
                url = urlsplit(access["endpoint"])
                require(url.scheme in {"https", "http"} and url.hostname and not url.username and not url.password and not url.query and not url.fragment, "endpoint must be an HTTP URL without embedded credentials/query/fragment")
                keys(access["credential"], {"env", "file"}, {"env"}, "credential")
                env_name(access["credential"]["env"])
                if "file" in access["credential"]:
                    file = access["credential"]["file"]
                    require(isinstance(file, str) and file and Path(file).expanduser().is_absolute(), "credential.file must be absolute or start with ~/")
            elif access["kind"] == "native-runtime":
                keys(access, {"provider", "kind", "runtime", "account_profile"}, {"runtime", "account_profile"}, f"access {name}")
                identifier(access["runtime"])
                require(isinstance(access["account_profile"], str) and access["account_profile"], "Native runtime needs an account profile reference")
            else:
                raise ConfigError(f"Unsupported access kind: {name}")
        self.models = {}
        self.hashes = {"providers.yaml": sha(provider_path)}
        for path in sorted((self.root / "models").glob("*.yaml")):
            model = read_config(path)
            keys(model, {"schema_version", "id", "selection", "routes"}, {"schema_version", "id", "selection", "routes"}, str(path))
            require(model["schema_version"] == 1, "Unsupported model schema")
            name = identifier(model["id"])
            require(name not in self.models, f"Duplicate model: {name}")
            selection = model["selection"]
            keys(selection, {"strategy", "route"}, {"strategy", "route"}, "selection")
            require(selection["strategy"] == "fixed", "Only fixed selection is implemented; round-robin/failover are not supported")
            require(isinstance(model["routes"], dict) and model["routes"], "Empty model routes")
            require(selection["route"] in model["routes"], "Fixed route does not exist")
            for route_id, route in model["routes"].items():
                identifier(route_id)
                keys(route, {"access", "model", "developments"}, {"access", "model", "developments"}, "route")
                require(route["access"] in self.accesses, "Unknown access")
                require(isinstance(route["model"], str) and route["model"] and not route["model"].startswith("-"), "Invalid wire model")
                require(isinstance(route["developments"], dict) and route["developments"], "Empty developments")
                for dev_id, dev in route["developments"].items():
                    identifier(dev_id)
                    keys(dev, {"parameters"}, {"parameters"}, "development")
                    safe_parameters(dev["parameters"])
            self.models[name] = model
            self.hashes[str(path.relative_to(self.root))] = sha(path)
        require(self.models, "No models/*.yaml found")

    def resolve(self, reference):
        require(isinstance(reference, str), "Development reference must be a string")
        parts = reference.split("/")
        require(len(parts) in {2, 3}, "Use model/development or model/route/development")
        for part in parts:
            identifier(part)
        require(parts[0] in self.models, f"Unknown model: {parts[0]}")
        model = self.models[parts[0]]
        route_id = model["selection"]["route"] if len(parts) == 2 else parts[1]
        require(route_id in model["routes"], "Unknown route")
        route = model["routes"][route_id]
        require(parts[-1] in route["developments"], "Unknown development for selected route")
        return copy.deepcopy({"reference": reference, "model_id": parts[0], "route": route_id,
                              "development": parts[-1], "access_id": route["access"],
                              "access": self.accesses[route["access"]], "model": route["model"],
                              "parameters": route["developments"][parts[-1]]["parameters"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate", "resolve"])
    parser.add_argument("--registry", type=Path, help="Default: MODEL_ACCESS_REGISTRY or ~/.config/model-access")
    parser.add_argument("--development")
    parser.add_argument("--check-credentials", action="store_true", help="Check referenced env/file credential presence locally; never print or save values")
    args = parser.parse_args()
    try:
        registry = Registry(args.registry)
        if args.command == "resolve":
            require(args.development, "resolve needs --development")
            result = registry.resolve(args.development)
            accesses = [result["access"]]
        else:
            result = {"valid": True, "models": sorted(registry.models), "accesses": sorted(registry.accesses), "source_hashes": registry.hashes}
            accesses = registry.accesses.values()
        if args.check_credentials:
            for access in accesses:
                if access["kind"] == "api":
                    read_credential(access["credential"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
