# GitHub Gist API

Returns the public gists for a GitHub user.

## Prerequisite

- Docker

## Run the container

From the project root:

```bash
docker build -t gist-api .
docker run --rm -p 8080:8080 gist-api
```

Then open `http://localhost:8080/octocat`.

If port `8080` is already in use:

```bash
docker ps
docker stop <container-name>
```

## Try the API

```bash
curl http://localhost:8080/health
curl http://localhost:8080/octocat
```

On Windows PowerShell, use `curl.exe` so the full JSON is printed:

```powershell
curl.exe http://localhost:8080/octocat
```

| Endpoint | Description |
| --- | --- |
| `GET /health` | Service health check |
| `GET /{username}` | Public gists for that GitHub user |

Optional query parameters: `page` (default `1`) and `per_page` (default `30`, max `100`).

```bash
curl "http://localhost:8080/octocat?page=1&per_page=10"
```

## Run tests

```bash
docker build --target test -t gist-api-test .
docker run --rm gist-api-test
```

The tests mock GitHub. The main test uses `octocat` and checks that the endpoint returns a list of gists.

Optional live test against the real GitHub API:

```bash
docker run --rm -e RUN_LIVE_TESTS=1 gist-api-test pytest -v
```
