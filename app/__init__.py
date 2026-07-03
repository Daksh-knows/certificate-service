"""Certificate Generation Service.

A clean-architecture microservice that renders configurable PDF certificates,
persists verification metadata, and stores/serves the generated files.

Layers (dependencies flow downward, never upward):

    api  ->  services  ->  {renderer, storage, verification}

The renderer is a pure function of (template, context) -> PDF bytes.
Storage and verification are swappable behind abstract base classes.
"""

__version__ = "1.0.0"
