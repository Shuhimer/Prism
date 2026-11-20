"""Expose the existing permitted tools within a model's configured input budget."""
from functools import lru_cache

from pydantic import BaseModel, ConfigDict, Field

from .compaction import estimate


class ToolSelection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    names: list[str] = Field(min_length=1, max_length=4)


SELECT = 'select_task_tools'


@lru_cache(maxsize=128)
def parameters(model):
    return model.model_json_schema()


def descriptions(tools):
    return [{'type': 'function', 'function': {'name': name, 'description': description,
             'parameters': parameters(model)}} for name, (model, description) in tools.items()]


def selection_schema(tools):
    return {'type': 'function', 'function': {'name': SELECT,
            'description': 'Select up to four tools by name for the next step. You may change this selection later. Selecting tools does not execute them.',
            'parameters': {'type': 'object', 'properties': {'names': {'type': 'array', 'minItems': 1,
                           'maxItems': 4, 'items': {'type': 'string', 'enum': list(tools)}}},
                           'required': ['names'], 'additionalProperties': False}}}


def compact_parameters(schema):
    """Keep top-level argument names/types and nested field names in large tool configurations.

    The server always validates the original Pydantic model. Catalog tools supply
    per-method controls and chart roles for nested analysis/chart configurations.
    """
    defs = schema.get('$defs', {})

    def project(value, expand=True):
        if not isinstance(value, dict):
            return value
        if '$ref' in value:
            definition = defs[value['$ref'].rsplit('/', 1)[-1]]
            if not expand:
                return {'type': definition.get('type', 'object')}
            return project(definition, False)
        compact = {}
        for key, item in value.items():
            if key in {'title','default','$defs','examples'}:
                continue
            if key == 'properties':
                compact[key] = {name: project(prop, expand) for name, prop in item.items()}
            elif key in {'anyOf','allOf','oneOf'}:
                compact[key] = [project(option, expand) for option in item]
            elif key in {'items','additionalProperties'}:
                compact[key] = project(item, expand)
            else:
                compact[key] = item
        return compact

    return project(schema)


class WindowTools:
    """Normal models see the full registry; smaller models can load tool schemas on demand."""
    def __init__(self, tools, fixed_messages, config):
        self.available = tools
        self.fixed_messages = fixed_messages
        self.budget = int(config.get('context_window', 1048576)) * .8
        self.menu = selection_schema(tools)
        self.schemas = descriptions(tools)
        self.on_demand = estimate(fixed_messages, self.schemas) >= self.budget
        if self.on_demand:
            self.schemas = [self.menu]

    def select(self, names):
        if not self.on_demand or any(name not in self.available for name in names):
            raise ValueError('Only the current task tools can be selected')
        chosen = {name:self.available[name] for name in names}
        schemas = [self.menu, *descriptions(chosen)]
        if estimate(self.fixed_messages, schemas) >= self.budget * .8:
            schemas = [self.menu, *[{'type':'function','function':{**item['function'],
                    'parameters':compact_parameters(item['function']['parameters'])}} for item in schemas[1:]]]
        if estimate(self.fixed_messages, schemas) >= self.budget:
            return {'error':'The selection is too large for this context. Select fewer tools or use a model with a larger context window.'}
        self.schemas = schemas
        return {'available_now':list(chosen)}
