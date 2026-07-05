# Lintito
Diff checking, feedback providing, architecture enforcing LLM-wrapper tool

## Local testing

The action's unit tests mock GitHub and the LLM, so they run fully offline.

```
pip install -r .github/actions/enforcer/requirements-dev.txt
cd .github/actions/enforcer && pytest
```
