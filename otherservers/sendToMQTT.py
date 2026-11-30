#
# Python script to publish diskspace and cputemp data to MQTT
# Copyright (C) Mark McIntyre
#
#

import paho.mqtt.client as mqtt
from paho.mqtt.publish import multiple
import os
import sys
import platform 
from crontab import CronTab
import configparser
import datetime
import shutil
import ssl
import subprocess

try:
    from psutil import boot_time
    boottime = True
except:
    boottime = False


def getBootTime():
    if boottime:
        last_reboot = boot_time()
        return datetime.datetime.fromtimestamp(last_reboot).strftime('%Y-%m-%dT%H:%M:%SZ')
    else:
        print('boot time not available')
        return 'unavailable'


def addCrontabs():
    local_path =os.path.dirname(os.path.abspath(__file__))
    cron = CronTab(user=True)
    for job in cron:
        if 'logToMQTT' in job.command:
            cron.remove(job)
            cron.write()
    job = cron.new(f'{local_path}/logToMQTT.sh >> /dev/null 2>&1')
    job.setall('*/5', '*', '*', '*', '*')
    cron.write()
    return 


def getTlsConfig(localcfg):
    mqport = int(localcfg['mqtt']['mqport'])
    cafile = localcfg['mqtt'].get('cafile', '')
    if cafile:
        tls = {'ca_certs':cafile, 'cert_reqs':ssl.CERT_NONE, 'tls_version':ssl.PROTOCOL_TLS}
    elif mqport == 8883:
        tls = {'ca_certs':None, 'cert_reqs':ssl.CERT_NONE, 'tls_version':ssl.PROTOCOL_TLS}
    else:
        tls = None
    return tls


def clientId(base):
    # MQTT client IDs must be unique per broker. Include the hostname so
    # several RMS hosts sharing one broker don't disconnect each other.
    return f'{base}-{platform.node()}'


def getCpuTemp():
    if sys.platform != 'win32':
        if os.path.isfile('/sys/class/thermal/thermal_zone0/temp'):
            cputemp = float(open('/sys/class/thermal/thermal_zone0/temp', 'r').readline().strip())/1000
        else:
            data = subprocess.check_output(['sensors', '-u']).decode('utf-8')
            data = data.split('\n')
            coretemps = [x for x in data if 'temp' in x and 'crit' not in x and ':' in x]
            ctmax = 0
            for ct in coretemps:
                thist = float(ct.split(':')[1])
                ctmax = max(thist, ctmax)
            cputemp = ctmax
    else:
        print('cputemp not supported on windows')
        cputemp=0
    return cputemp


def sendOtherData(cputemp=None, diskspace=None, localcfg=None):
    if localcfg is None:
        srcdir = os.path.split(os.path.abspath(__file__))[0]
        localcfg = configparser.ConfigParser()
        localcfg.read(os.path.join(srcdir, 'config.ini'))

    broker = localcfg['mqtt']['broker']
    mqport = int(localcfg['mqtt']['mqport'])
    auth = {'username': localcfg['mqtt']['username'], 'password': localcfg['mqtt']['password']}
    tls = getTlsConfig(localcfg)
    clientid = clientId('serverstatus')

    hname = platform.uname().node

    usage = shutil.disk_usage('.')
    # this shows how much space is unavailable. (not the same as 'used')
    diskspace = round((1 - usage.free/usage.total)*100, 2)
    cputemp = getCpuTemp()
    lastboot = getBootTime()

    topicroot = 'servers'
    msgs = [(f'{topicroot}/{hname}/cputemp', cputemp, 1, True),
            (f'{topicroot}/{hname}/diskspace', diskspace,1, True),
            (f'{topicroot}/{hname}/lastboot', lastboot,1, True)]
    
    ret = multiple(msgs=msgs, hostname=broker, port=mqport, client_id=clientid, keepalive=60, auth=auth, tls=tls)

    return ret


def test_mqtt(localcfg=None):
    if localcfg is None:
        srcdir = os.path.split(os.path.abspath(__file__))[0]
        localcfg = configparser.ConfigParser()
        localcfg.read(os.path.join(srcdir, 'config.ini'))
    broker = localcfg['mqtt']['broker']
    mqport = int(localcfg['mqtt']['mqport'])
    auth = {'username': localcfg['mqtt']['username'], 'password': localcfg['mqtt']['password']}
    tls = getTlsConfig(localcfg)
    clientid = clientId('serverstatus')

    topicroot = 'testing'
    hname = platform.uname().node
    msgs = [(f'{topicroot}/{hname}/test', f'test from {hname}', 1, True)]
    
    ret = multiple(msgs=msgs, hostname=broker, port=mqport, client_id=clientid, keepalive=60, auth=auth, tls=tls)
    print("send from {}, result {}".format(hname, ret))


if __name__ == '__main__':
    if sys.argv[1] == 'test':
        test_mqtt()
    else:
        print('no direct usage')
