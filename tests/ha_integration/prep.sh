# test-only copy: no frontend/http deps
SRC=$1
rm -rf custom_components/smart_heating && cp -r $SRC custom_components/smart_heating
python3 - <<'P'
import json
p='custom_components/smart_heating/manifest.json'; m=json.load(open(p)); m['dependencies']=[]; json.dump(m,open(p,'w'))
p='custom_components/smart_heating/__init__.py'; s=open(p).read()
s=s.replace("    await hass.http.async_register_static_paths([","    if hass.http: await hass.http.async_register_static_paths([",1)
s=s.replace("    add_extra_js_url(hass, _card_url())","    if hass.http: add_extra_js_url(hass, _card_url())",1)
open(p,'w').write(s)
P
