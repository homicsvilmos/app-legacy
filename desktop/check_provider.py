"""Public provider check only. No account or login required."""
import json
from urllib.request import urlopen
from kreta import IDP

with urlopen('https://idp.e-kreta.hu/.well-known/openid-configuration', timeout=25) as response:
    metadata = json.load(response)
checks = {
    'issuer': metadata['issuer'] == 'https://idp.e-kreta.hu',
    'authorize': metadata['authorization_endpoint'] == IDP+'authorize',
    'token': metadata['token_endpoint'] == IDP+'token',
    'code': 'code' in metadata['response_types_supported'],
    'PKCE': 'S256' in metadata['code_challenge_methods_supported'],
    'grades': 'kreta-ellenorzo-webapi.public' in metadata['scopes_supported'],
    'mail': 'kreta-eugyintezes-webapi.public' in metadata['scopes_supported'],
}
for name, passed in checks.items():
    print(name, 'OK' if passed else 'FAILED')
raise SystemExit(0 if all(checks.values()) else 1)
