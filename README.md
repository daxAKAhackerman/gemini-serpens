# Gemini Serpens

A Python framework to create dynamic [Gemini](https://geminiprotocol.net/) applications, inspired by [FastAPI](https://fastapi.tiangolo.com/). 

## Features

- Decorator pattern that makes creating application endpoints super simple
- TCP connections handled in separate threads
- Application routers that can be mounted using prefixes
- Support for virtual hosting allowing to serve different apps based on the requested hostname
- Simple handling of client TLS certificates and user input using function arguments and typing
- Support for serving static files and directories
- Support for parametrized paths
- Worker threads to run asynchronous tasks
- Permanent failure responses can be returned to the user by raising exceptions
- Classes to easily generate main content (e.g. gemtext and mimetypes) and companion specs content (robots.txt and gemsub)
- Certificate generation utility
- And more (probably)!

## Why

While most Gemini servers focus on serving static content, some of them do support CGI (as well as SCGI and FastCGI). However, I felt that a Python framework using 'FastAPI-like' patterns would be simpler and less intimidating for newcomers. If you want more details, or if you want to see an example application, come visit my Gemini capsule at [gemini://gemini.hackerman.ca/]!

## Installation

```bash
# Install Serpens
$ pip install gemini-serpens
```

## Documentation

The module is typed and contains docstring, but I might eventually create an actual doc. In the meantime, Gemini being a rather simple protocol, pretty much all of the features fit in an example file that can be found [here](examples/main.py). 

## Generating certificates

While certificates can be generated using OpenSSL or other similar software, a small CLI is available in Serpens to help you do just that.

```
usage: generate-certificate [-h] [-n NAME] --hostname HOSTNAME [-a ALT_NAME] -l LIFETIME

Generates self-signed certificate to be used by the Gemini server

options:
  -h, --help            show this help message and exit
  -n, --name NAME       the name to give to generated files (<name>.crt and <name>.key) (default:
                        serpens)
  --hostname HOSTNAME   the name of the server (IP or DNS) (e.g. mycapsule.hackerman.ca)
  -a, --alt-name ALT_NAME
                        the subject alternative name (IP or DNS) to attach to the certificate (can be
                        specified multiple times)
  -l, --lifetime LIFETIME
                        the lifetime in days of the certificate

Hack the planet!
```


## systemd setup

On a UNIX system, the simplest way to run a Serpens server is through systemd. Just create a folder, spin up a virtual environment, install Serpens and create your app. Then create a file such as `/etc/systemd/system/gemini-serpens.service` with the following content:

```
[Unit]
Description=Gemini Serpens server
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/my-gemini-app

ExecStart=/opt/my-gemini-app/.venv/bin/python main.py

Restart=on-failure
RestartSec=5

NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

Then, enable it at boot with `sudo systemctl daemon-reload && sudo systemctl enable gemini-serpens.service` and start it with `sudo systemctl start gemini-serpens.service`!

## Roadmap

- [X] Virtual hosting support
- [X] Worker threads to execute async tasks
- [X] Path parameters
- [ ] IPv6 support
- [ ] Allow setting a maximum number of threads
- [ ] Configurable rate limiting
- [ ] Proper documentation
- [ ] Scheduler threads to run periodic tasks
- [ ] Request and response middlewares

---

> This repository contains no AI-generated code and was made with :heart: by [@daxAKAhackerman](https://github.com/daxAKAhackerman/)
