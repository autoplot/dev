# Run with desktop Python to regenerate standalone Jython readers.
from pathlib import Path

p = Path(__file__).parent
common = (p / 'environment.py').read_text()
base = """tr=getParam('timerange','2026-01-01T00:00:00Z/PT1200S','timerange to load')
seed=getParam('seed',42,'Mission seed')
"""
stride = "stride=getParam('stride',1,'Keep every Nth native sample (no averaging)',{'min':1})\n"
channels = """ne=getParam('nEnergy',64,'Energy channels',{'min':2})
na=getParam('nAngle',19,'Pitch angle channels',{'min':2})
"""


def write(name, title, description, params, validation, body):
    header = "setScriptTitle(%r)\nsetScriptDescription('''\n<html>\n%s\n</html>\n''')\n\n" % (title, description)
    text = (header + base + params + '\n' + validation
            + 'tr=datumRange(tr)\n\n' + common + '\n'
            + 'monitor.started()\ntry:\n    ' + body
            + '\nfinally:\n    monitor.finished()\n')
    (p / (name + '.jyds')).write_text(text)


check_stride = "if stride<1: raise ValueError('stride must be positive')\n"
check_channels = "if ne<2 or na<2: raise ValueError('At least two energy and pitch angle channels required')\n"
for name, species, rank in [('ions',0,2), ('electrons',1,2),
                            ('ions3d',0,3), ('electrons3d',1,3)]:
    particle = ['Ion', 'Electron'][species]
    description = 'Synthetic %s differential number flux during repeated cusp crossings.<br>\n' % particle.lower()
    if rank == 2:
        description += 'Time and energy; solid-angle-weighted mean of the pitch-angle distribution.'
    else:
        description += 'Time, energy and pitch angle.'
    write(name, 'Synthetic Cusp %s Analyzer (Rank %d)' % (particle, rank),
          description, stride + channels, check_stride + check_channels,
          'result=plasma(%d,%d,tr,seed,stride,ne,na)' % (species,rank))

write('magnetometer', 'Synthetic Cusp Magnetometer',
      'Simulate magnetic field measurements during repeated cusp crossings.<br>\nIncludes geomagnetic background, current sheets, turbulence, waves and instrument noise.',
      stride + "product=getParam('product','B','Magnetic product',['B','B0','Delta_B','Bmag','Cusp_Index'])\n",
      check_stride, 'result=magnetometer(tr,seed,stride,product)')
write('ephemeris', 'Synthetic Spacecraft Ephemeris',
      'Synthetic circular orbit with a 90-minute period.<br>\nDefault bundle: L, MLT, MLat, R. Magnetic coordinates are geometric proxies.',
      stride + "product=getParam('product','Ephemeris','Orbit product',['Ephemeris','L','MLT','MLat','R','Position','Altitude'])\n",
      check_stride, 'result=ephemeris(tr,seed,stride,product)')
write('regions', 'Synthetic Cusp Regions',
      'Nominal plasma region intervals for each orbit intersecting the requested time range.',
      '', '', 'result=events(tr,seed,1)')
write('events', 'Synthetic Cusp Events',
      'Nominal scientific event intervals for each orbit intersecting the requested time range.',
      '', '', 'result=events(tr,seed,0)')
write('msc', 'Synthetic Plasma Waveform Instrument',
      'Synchronized electric and magnetic waveform packets at 2048 samples/s.<br>MSC-inspired magnetic measurements with a complementary synthetic electric sensor.',
      "stride=getParam('stride',1,'Keep every Nth waveform packet (no averaging)',{'min':1})\n" + "product=getParam('product','B','Waveform product',['B','E','EB','Bx','By','Bz','Ex','Ey','Ez'])\n",
      check_stride, 'result=msc(tr,seed,stride,product)')
