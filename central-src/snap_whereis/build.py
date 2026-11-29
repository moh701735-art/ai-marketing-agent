# يبني out/snap-whereis.txt من ops/snap-whereis.py
import base64, lzma, os
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, '..', 'ops', 'snap-whereis.py'), encoding='utf-8').read()
patch = "import os, sys\nBASE = os.environ.get('SW_BASE', '/opt/central/')\nSRC = %r\ncompile(SRC, 'snap-whereis.py', 'exec')\ndst = BASE + 'ops/snap-whereis.py'\nif not os.path.isdir(BASE + 'ops'): sys.exit('PATCH FAIL (nothing written): ' + BASE + 'ops not found')\nopen(dst, 'w', encoding='utf-8').write(SRC); os.chmod(dst, 0o755)\nprint('APPLYWHERE_OK ops/snap-whereis.py written (read-only)')\n" % src
b = base64.b64encode(lzma.compress(patch.encode('utf-8'))).decode()
open(os.path.join(H, '..', '..', 'out', 'snap-whereis.txt'), 'w').write("echo '" + b + "' | base64 -d | xz -d | python3 && cd /opt/central && SA_SLUG=mohm python3 ops/snap-whereis.py\n")
print('ok')
