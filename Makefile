BLOOD ?= .blood/bin/blood

.PHONY: run test check clean

btop-blood: main.blood metrics.blood network.blood draw.blood platform.blood hardware.blood package.blood package.lock
	$(BLOOD) build -o ./btop-blood

run: btop-blood
	./btop-blood

test: btop-blood
	$(BLOOD) test
	python3 tests/pty_smoke.py

check:
	$(BLOOD) check
	$(BLOOD) lint

clean:
	rm -f btop-blood
