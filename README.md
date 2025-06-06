---
title: Novel Heroes
emoji: 📚
colorFrom: pink
colorTo: gray
sdk: gradio
sdk_version: 5.33.0
python_version: 3.12
app_file: app.py
pinned: false
license: mit
short_description: WIP
---

<!-- Check out the configuration reference at https://huggingface.co/docs/hub/spaces-config-reference -->


# Novel Heroes

## What is this?


## Development

After cloning the repository, you can run the following command to install the dependencies:

```sh
uv sync --frozen
```

- If you don't need to develop Modal integration, you can add `--no-dev` to the command above to skip installing the development dependencies.


## Gradio


### Run locally

```sh
uv run gradio app.py
```

### Deploy

```sh
uv export --format requirements-txt --no-dev > requirements.txt
git add requirements.txt
git commit -m "Update requirements.txt"
git push
```


## Modal

### Setup Modal Tokens

1. Open "Settings" page in Modal dashboard.
2. Open "API Tokens" page and create a new token.
    - Note: You need to stay open the page until you run the command on the page.
3. Go to Hugging Face Spaces and open the "Settings" page.
4. Add "New secret" with the name `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET` and paste the tokens you created in step 2.

### Setup Hugging Face Tokens

1. Open "Settings" page in Hugging Face, go to "Access Tokens" page.
2. Create a new token. The token should have `read` access.
3. Go to Modal dashboard and open "Secrets" page.
4. Create a new secret with the choice of `Custom` with the following.
    - Name: "huggingface-secret"
    - Environment Variable:
        - Key: `HUGGINGFACE_TOKEN`, Value: `<your-huggingface-token>`


### Run on Modal:

This command will run the `main.py` only once on Modal.

```sh
uv run modal run modal/main.py
```

### Deploy to Modal:

This command will deploy the `main.py` to Modal, allowing it to run continuously.

```sh
uv run modal deploy modal/main.py
```

### Run deployed modal app:

This command will run the `invoke.py` file, which is used to invoke the deployed Modal app.
This is useful for testing the deployed app.

```sh
uv run modal/invoke.py
```
