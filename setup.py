from setuptools import setup, find_packages

setup(
    name="pact-lang",
    version="0.3.0",
    packages=find_packages(),
    install_requires=[
        "click",
        "anthropic",
        "pydantic>=2.0",
        "pytest",
        "flask>=3.0",
    ],
    entry_points={
        "console_scripts": [
            "pact=pact.cli:main",
        ],
    },
    python_requires=">=3.10",
    description="Pact — Intent-first programming for the AI-collaborative era",
    author="Shalon",
)
