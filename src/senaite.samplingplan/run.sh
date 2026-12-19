#!/bin/bash
# run a script in a one-off ZEO client with the live add-on source mounted (ro)
exec docker run --rm --network senaite_default -e ZEO_ADDRESS=zeo:8100 -e APPLY \
  -v ~/senaite/addons/senaite.samplingplan/src/senaite/samplingplan:/home/senaite/senaitelims/src/senaite.samplingplan/src/senaite/samplingplan:ro \
  -v ~/senaite/addons/scripts:/scripts:ro --entrypoint bash senaite-local:samplingplan \
  -c "gosu senaite python /docker-initialize.py >/dev/null && gosu senaite bin/instance run /scripts/$1"
