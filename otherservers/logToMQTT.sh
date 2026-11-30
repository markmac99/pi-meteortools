#!/bin/bash
# Copyright (C) Mark McIntyre
#

source ~/.bashrc
here="$( cd "$(dirname "$0")" >/dev/null 2>&1 ; pwd -P )"
cd $here
source ~/miniconda3/etc/profile.d/conda.sh
conda activate openhabstuff

cd $here
python -c "from sendToMQTT import sendOtherData ; sendOtherData() ; "
