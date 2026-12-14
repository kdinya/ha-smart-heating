# Тести на справжньому Home Assistant (не в CI)

Потрібен пакет `homeassistant`, тому `python -m unittest discover tests` їх не запускає (файли названі `ha_*.py`).

```bash
python3.13 -m venv /tmp/havenv && /tmp/havenv/bin/pip install homeassistant pytest-homeassistant-custom-component
mkdir /tmp/hatest && cp tests/ha_integration/{conftest.py,prep.sh,pytest.ini} /tmp/hatest/
cp tests/ha_integration/ha_stage1.py /tmp/hatest/test_stage1.py
cp tests/ha_integration/ha_stage2.py /tmp/hatest/test_stage2.py
cp tests/ha_integration/ha_manual.py /tmp/hatest/test_manual.py   # кнопки на реле, вимкнення HA
cp tests/ha_integration/ha_power.py /tmp/hatest/test_power.py     # етап 5: відключення, інвертор
mkdir -p /tmp/hatest/custom_components
cd /tmp/hatest && bash prep.sh <repo>/custom_components/smart_heating   # тестова копія без frontend/http
T=$(/tmp/havenv/bin/python -c "import pytest_homeassistant_custom_component as p,os;print(os.path.dirname(p.__file__))")/testing_config/custom_components
ln -sfn /tmp/hatest/custom_components/smart_heating $T/smart_heating   # пакет перекриває локальний custom_components
/tmp/havenv/bin/python -m pytest -q -s test_stage1.py test_stage2.py test_manual.py test_power.py
```

Щоб порівняти зі старою версією, запусти `prep.sh` з її `custom_components/smart_heating` і повтори той самий прогін.
Перевірено на HA 2026.2.3 (Python 3.13) і 2026.10.4 (Python 3.14).
