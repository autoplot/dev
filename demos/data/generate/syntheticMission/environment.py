# Shared model source; build.py embeds this in each standalone reader.
from java.lang import Math, Boolean
from java.util import Random
from org.das2 import CancelledOperationException
from org.das2.datum import Units
from org.das2.qds import DDataSet, QDataSet

EPOCH = '2026-01-01T00:00:00Z'
PERIOD = 5400.0
PI = Math.PI

def g(x,c,w):
    return Math.exp(-0.5*((x-c)/w)**2)

def step(x):
    return 0.5*(1.0+Math.tanh(x))

def window(x,a,b,w):
    return step((x-a)/w)-step((x-b)/w)

def orbitModel(o,seed):
    r=Random(long(seed)+1000003L*long(o))
    return (max(-100.,min(100.,r.nextGaussian()*35.0)), Math.exp(0.25*r.nextGaussian()), Math.exp(0.2*r.nextGaussian()), r.nextDouble()*2*PI)

def environment(t,seed):
    o=long(Math.floor(t/PERIOD))
    shift,amp,temp,phase=orbitModel(o,seed)
    p=t-o*PERIOD-shift
    c=window(p,250.,990.,12.)
    patch=0.65+0.7*g(p,430.,35.)+1.1*g(p,630.,60.)+0.8*g(p,860.,25.)
    fluct=0.22*Math.sin(t*0.083+phase)+0.13*Math.sin(t*0.31+phase)+0.07*Math.sin(t*1.73+phase)
    return p,c,patch,amp,temp,fluct,phase

def thermal(e,T,A):
    x=e/T
    return A*x*Math.exp(1.-x)

def peak(e,E,w,A):
    return A*g(Math.log(e/E),0.,w)

def coordinates(rate,stride,tr):
    epoch=datum(EPOCH).doubleValue(Units.us2000)
    a=(tr.min().doubleValue(Units.us2000)-epoch)*rate/1.e6/stride
    b=(tr.max().doubleValue(Units.us2000)-epoch)*rate/1.e6/stride
    first=long(Math.ceil(a)); stop=long(Math.ceil(b))
    return epoch,first,stop

def axis(n,name,units):
    d=DDataSet.createRank1(n)
    d.putProperty(QDataSet.NAME,name)
    d.putProperty(QDataSet.LABEL,name.replace('_',' '))
    d.putProperty(QDataSet.TITLE,'Synthetic '+name.replace('_',' '))
    d.putProperty(QDataSet.DESCRIPTION,'Synthetic mission coordinate or measurement: '+name.replace('_',' ')+'.')
    d.putProperty(QDataSet.UNITS,units)
    return d

def meta(d,name,units,tt):
    d.putProperty(QDataSet.NAME,name)
    d.putProperty(QDataSet.LABEL,name.replace('_',' '))
    d.putProperty(QDataSet.TITLE,'Synthetic '+name.replace('_',' '))
    d.putProperty(QDataSet.DESCRIPTION,'Synthetic mission coordinate or measurement: '+name.replace('_',' ')+'.')
    d.putProperty(QDataSet.UNITS,units)
    d.putProperty(QDataSet.DEPEND_0,tt)
    return d

def clock(rate,stride,tr,limit):
    epoch,first,stop=coordinates(rate,stride,tr)
    n=stop-first
    if n>limit:
        raise ValueError('Request too large; increase stride or shorten timerange')
    if n<0: raise ValueError('Invalid timerange')
    n=int(n)
    tt=axis(n,'Epoch',Units.us2000)
    tt.putProperty(QDataSet.MONOTONIC,Boolean.TRUE)
    for i in xrange(n):
        if monitor.isCancelled(): raise CancelledOperationException()
        tt.putValue(i,epoch+(first+i)*stride*1.e6/rate)
    return tt,first,n

def plasma(species,rank,tr,seed,stride,ne,na):
    if stride<1 or ne<2 or na<2: raise ValueError('Invalid channel count or stride')
    tt,first,n=clock(1.,stride,tr,max(1,4000000/(ne*na)))
    ee=axis(ne,'Energy',Units.lookupUnits('eV'))
    ee.putProperty(QDataSet.SCALE_TYPE,'log')
    pa=axis(na,'Pitch_Angle',Units.degrees)
    angles=[]; weights=[]
    for k in xrange(na):
        a=180.*k/(na-1); angles.append(a); pa.putValue(k,a)
        lo=max(0.,a-90./(na-1)); hi=min(180.,a+90./(na-1))
        weights.append((Math.cos(lo*PI/180.)-Math.cos(hi*PI/180.))/2.)
    for j in xrange(ne): ee.putValue(j,10.*Math.pow(3000.,j/float(ne-1)))
    if rank==3: d=DDataSet.createRank3(n,ne,na)
    else: d=DDataSet.createRank2(n,ne)
    monitor.setTaskSize(n)
    for i in xrange(n):
        if monitor.isCancelled(): raise CancelledOperationException()
        monitor.setTaskProgress(i)
        tick=(first+i)*stride; t=float(tick)
        p,c,patch,amp,temp,f,phase=environment(t,seed)
        hot=1.-step((p-250.)/15.)
        # Restore quiet magnetosphere smoothly late in the orbit.
        hot=max(hot,step((p-4200.)/250.))
        cold=(1.-hot)*(1.-c)
        r=Random(long(seed)+tick*1000003L+species*7919L)
        for j in xrange(ne):
            e=ee.value(j)
            if species==0:
                h=hot*thermal(e,4500.,2.e3)
                s=c*patch*thermal(e,450.*temp*Math.exp(f),2.e5)
                delay=90.*Math.sqrt(1000./e)
                q=c*peak(e,1200.,1.3,1.)*(8.e5*g(p,285.+delay,35.)+5.e5*g(p,690.+delay,35.))
                b=c*(0.8*g(p,480.,30.)+g(p,675.,45.)+0.6*g(p,910.,25.))*peak(e,80.*Math.exp(f),0.5,3.e5)
                co=c*(g(p,610.,40.)+0.7*g(p,840.,30.))*peak(e,180.,0.8,2.e5)
                z=cold*thermal(e,30.,2.e3)
                width=12.+35./(1.+Math.sqrt(e/300.))
            else:
                h=hot*thermal(e,1800.,8.e3)
                s=c*patch*thermal(e,85.*temp*Math.exp(f),8.e5)
                q=c*g(p,625.,40.)*thermal(e,550.,2.e5)
                b=c*patch*thermal(e,25.,8.e4)
                co=0.; z=cold*thermal(e,20.,1.e3)
                width=18.+30./(1.+Math.sqrt(e/100.))
            total=0.
            for k in xrange(na):
                a=angles[k]
                v=h*(0.02+0.98*g(a,90.,30.))
                if species==0:
                    v=v+s*(0.8+0.2*Math.cos(a*PI/180.))+q*g(a,0.,width)+b*g(a,180.,14.)+co*g(a,135.+12.*Math.sin(p/45.),13.)+z*(0.2+0.8*g(a,180.,25.))
                else:
                    v=v+s*(0.3+0.7*g(a,0.,width))+q*g(a,0.,15.)+b*g(a,180.,35.)+z
                v=v*amp*Math.exp(f+0.15*r.nextGaussian())+3.*Math.exp(0.4*r.nextGaussian())
                if rank==3: d.putValue(i,j,k,v)
                total=total+weights[k]*v
            if rank==2: d.putValue(i,j,total)
    name=['Ion_Flux','Electron_Flux'][species]
    meta(d,name,Units.lookupUnits('cm^-2 s^-1 sr^-1 eV^-1'),tt)
    d.putProperty(QDataSet.DEPEND_1,ee)
    if rank==3: d.putProperty(QDataSet.DEPEND_2,pa)
    d.putProperty(QDataSet.SCALE_TYPE,'log')
    return d

def magnetometer(tr,seed,stride,product):
    tt,first,n=clock(16.,stride,tr,2000000)
    if product=='Bmag' or product=='Cusp_Index': d=DDataSet.createRank1(n)
    else: d=DDataSet.createRank2(n,3)
    monitor.setTaskSize(n)
    for i in xrange(n):
        if monitor.isCancelled(): raise CancelledOperationException()
        monitor.setTaskProgress(i)
        tick=(first+i)*stride; t=tick/16.
        p,c,patch,amp,temp,f,phase=environment(t,seed)
        theta=2.*PI*(t%PERIOD)/PERIOD
        bg=[10500.*Math.cos(theta),850.+400.*Math.sin(theta),46500.+3000.*Math.sin(theta)]
        r=Random(long(seed)+tick*1000033L+17L)
        a=0.8+9.*c*patch*amp
        w1=14.*g(p,380.,45.); w2=22.*g(p,785.,55.); w3=5.*g(p,635.,8.)
        dx=45.*c+a*f*3.+w1*Math.sin(2*PI*.35*t)+w2*Math.sin(2*PI*1.2*t)+w3*Math.sin(2*PI*3.5*t)
        dy=-120.*c+55.*window(p,390.,465.,2.)-80.*window(p,580.,680.,3.)+65.*window(p,820.,890.,2.)+a*Math.sin(t*.71+phase)+w1*Math.cos(2*PI*.35*t)-w2*Math.cos(2*PI*1.2*t)+w3*Math.cos(2*PI*3.5*t)
        dz=-8.*c-12.*c*patch+a*.25*Math.sin(t*1.13+phase)
        delta=[dx,dy,dz]; measured=[]
        for k in xrange(3): measured.append(bg[k]+delta[k]+.2*r.nextGaussian())
        if product=='Bmag': d.putValue(i,Math.sqrt(measured[0]**2+measured[1]**2+measured[2]**2))
        elif product=='Cusp_Index': d.putValue(i,c)
        else:
            v=measured
            if product=='B0': v=bg
            if product=='Delta_B': v=delta
            for k in xrange(3): d.putValue(i,k,v[k])
    u=Units.lookupUnits('nT')
    if product=='Cusp_Index': u=Units.dimensionless
    meta(d,product,u,tt)
    if d.rank()==2: d.putProperty(QDataSet.DEPEND_1,dataset(['Bx','By','Bz']))
    return d

def ephemeris(tr,seed,stride,product):
    tt,first,n=clock(1.,stride,tr,2000000)
    re=Units.lookupUnits('Re')
    km=Units.lookupUnits('km')
    names=['L','MLT','MLat','R']
    units=[Units.dimensionless,Units.hours,Units.degrees,re]
    labels=['L','MLT','MLat','R']
    descriptions=['Dipole L-shell estimated from magnetic latitude and radial distance.',
        'Magnetic local time proxy derived from orbital longitude.',
        'Magnetic latitude proxy in the aligned dipole coordinate system.',
        'Geocentric radial distance in Earth radii (6371 km).']
    formats=['%.2f','%.2f','%.1f','%.3f']
    if product=='Ephemeris': d=DDataSet.createRank2(n,4)
    elif product=='Position': d=DDataSet.createRank2(n,3)
    else: d=DDataSet.createRank1(n)
    monitor.setTaskSize(n)
    for i in xrange(n):
        if monitor.isCancelled(): raise CancelledOperationException()
        monitor.setTaskProgress(i)
        t=float((first+i)*stride); theta=2.*PI*(t%PERIOD)/PERIOD+1.0
        inc=85.*PI/180.; radius=6871.
        x=radius*Math.cos(theta); y=radius*Math.sin(theta)*Math.cos(inc); z=radius*Math.sin(theta)*Math.sin(inc)
        lat=Math.asin(z/radius)
        r=radius/6371.
        values=[r/(Math.cos(lat)**2),(12.+Math.atan2(y,x)*12./PI)%24.,lat*180./PI,r]
        if product=='Ephemeris':
            for k in xrange(4): d.putValue(i,k,values[k])
        elif product=='Position':
            d.putValue(i,0,x); d.putValue(i,1,y); d.putValue(i,2,z)
        elif product=='Altitude': d.putValue(i,radius-6371.)
        else: d.putValue(i,values[names.index(product)])
    if product=='Ephemeris':
        descriptor=DDataSet.createRank2(4,0)
        for k in xrange(4):
            descriptor.putProperty(QDataSet.NAME,k,names[k])
            descriptor.putProperty(QDataSet.LABEL,k,labels[k])
            descriptor.putProperty(QDataSet.TITLE,k,'Synthetic '+labels[k])
            descriptor.putProperty(QDataSet.DESCRIPTION,k,descriptions[k])
            descriptor.putProperty(QDataSet.UNITS,k,units[k])
            descriptor.putProperty(QDataSet.FORMAT,k,formats[k])
        d.putProperty(QDataSet.BUNDLE_1,descriptor)
        d.putProperty(QDataSet.DEPEND_0,tt)
        d.putProperty(QDataSet.NAME,'Ephemeris')
        d.putProperty(QDataSet.LABEL,'Ephemeris')
        d.putProperty(QDataSet.TITLE,'Synthetic Spacecraft Ephemeris')
        d.putProperty(QDataSet.DESCRIPTION,'Dipole L-shell, magnetic local time, magnetic latitude and radial distance for a simplified circular orbit. Magnetic coordinates are geometric proxies, not field-traced coordinates.')
    elif product in names:
        k=names.index(product)
        meta(d,product,units[k],tt)
        d.putProperty(QDataSet.DESCRIPTION,descriptions[k])
        d.putProperty(QDataSet.FORMAT,formats[k])
    else:
        meta(d,product,km,tt)
        if product=='Position': d.putProperty(QDataSet.DEPEND_1,dataset(['X','Y','Z']))
    return d

REGIONS=[(0,235,0x64748B,'Dayside magnetosphere'),(235,265,0xEAB308,'Cusp entry'),(265,975,0x299B87,'Cusp'),(975,1005,0xEAB308,'Cusp exit'),(1005,4200,0x668AC8,'Polar cap'),(4200,5400,0x64748B,'Magnetosphere')]
EVENTS=[(245,255,0xD97706,'Entry current sheet'),(300,510,0x397BC5,'Dispersed ions 1'),(335,425,0x8055AA,'Wave packet 1'),(390,465,0xD97706,'Internal current sheet'),(395,465,0x299B87,'Plasma patch 1'),(450,510,0x397BC5,'Ion beam 1'),(570,650,0x397BC5,'Ion conic 1'),(570,690,0x299B87,'Plasma patch 2'),(585,665,0x397BC5,'Accelerated electrons'),(627,643,0x8055AA,'Magnetic wave burst'),(630,720,0x397BC5,'Ion beam 2'),(705,930,0x397BC5,'Dispersed ions 2'),(730,840,0x8055AA,'Wave packet 2'),(810,870,0x397BC5,'Ion conic 2'),(835,885,0x299B87,'Plasma patch 3'),(885,935,0x397BC5,'Ion beam 3'),(985,995,0xD97706,'Exit current sheet')]

def events(tr,seed,regions):
    epoch=datum(EPOCH).doubleValue(Units.us2000)
    a=(tr.min().doubleValue(Units.us2000)-epoch)/1.e6
    b=(tr.max().doubleValue(Units.us2000)-epoch)/1.e6
    first=long(Math.floor(a/PERIOD))-1; last=long(Math.floor(b/PERIOD))+1
    rows=EVENTS
    if regions: rows=REGIONS
    result=None
    monitor.setTaskSize(last-first+1)
    for o in xrange(int(first),int(last+1)):
        if monitor.isCancelled(): raise CancelledOperationException()
        monitor.setTaskProgress(o-first)
        shift,amp,temp,phase=orbitModel(o,seed)
        for lo,hi,color,label in rows:
            l=o*PERIOD+lo+shift; h=o*PERIOD+hi+shift
            if regions:
                if lo==0: l=o*PERIOD
                if hi==5400: h=(o+1)*PERIOD
            if l<b and h>a:
                r=datumRange([Units.us2000.createDatum(epoch+l*1.e6),Units.us2000.createDatum(epoch+h*1.e6)])
                result=createEvent(result,r,color,label)
    if result is None: result=DDataSet.createRank2(0,4)
    return result

# Synchronized E/B waveform packets: one second acquired every four seconds.
def msc(tr,seed,stride,product):
    fs=2048.; ns=2048; packetPeriod=4.
    names=['Bx','By','Bz','Ex','Ey','Ez']
    if product=='B': indices=[0,1,2]
    elif product=='E': indices=[3,4,5]
    elif product=='EB': indices=[0,1,2,3,4,5]
    else: indices=[names.index(product)]
    nc=len(indices)
    tt,first,n=clock(1./packetPeriod,stride,tr,4000000//(ns*nc))
    offsets=axis(ns,'Sample_Offset',Units.seconds)
    offsets.putProperty(QDataSet.DESCRIPTION,'Time offset from the start of each waveform packet; 2048 samples per second.')
    for j in xrange(ns): offsets.putValue(j,j/fs)
    if nc==1: d=DDataSet.createRank2(n,ns)
    else: d=DDataSet.createRank3(n,ns,nc)
    monitor.setTaskSize(n)
    for i in xrange(n):
        if monitor.isCancelled(): raise CancelledOperationException()
        monitor.setTaskProgress(i)
        tick=(first+i)*stride
        t=tick*packetPeriod
        p,c,patch,amp,temp,fluct,phase=environment(t,seed)
        r=Random(long(seed)+tick*1000037L+38191L)
        sheets=0.
        for center in [250.,390.,465.,580.,680.,820.,890.,990.]:
            sheets+=g(p,center,8.)
        broad=Math.sqrt(amp*(0.0004+0.035*c*patch*Math.exp(fluct)+0.10*sheets))
        alf=Math.sqrt(amp)*(0.015+0.5*g(p,380.,45.)+0.7*g(p,785.,55.))
        # Mode tuples: frequency Hz, B amplitude nT, phase speed km/s,
        # propagation sign, ellipticity, direction tilt radians.
        modes=[]
        for k in xrange(12):
            hz=5.*Math.pow(180.,(k+r.nextDouble())/12.)
            modes.append((hz,broad*Math.pow(hz/5.,-0.33)/Math.sqrt(12.),300.+700.*r.nextDouble(),1-2*(k%2),0.2+0.7*r.nextDouble(),0.45*r.nextGaussian()))
        modes.append((3.5,alf,350.,1,0.25,0.15))
        for center,frequency,chirp,width,sign in [(480.,90.,0.012,30.,1),(675.,350.,-0.009,45.,-1),(860.,220.,0.003,25.,1)]:
            hz=max(15.,min(850.,frequency*temp*Math.exp(chirp*max(-100.,min(100.,p-center)))))
            modes.append((hz,0.7*Math.sqrt(amp)*g(p,center,width),4500.+5.*hz,sign,0.9,0.12))
        # Each mode has transverse basis u=(cos tilt,0,-sin tilt), v=(0,1,0).
        # k=(sin tilt,0,cos tilt); E=-v_phase*k cross B (Faraday law).
        # Use oscillator recurrences rather than transcendental calls per sample.
        oscillators=[]
        for hz,a,speed,sign,ell,tilt in modes:
            ph=2.*PI*r.nextDouble(); delta=2.*PI*hz/fs
            ct=Math.cos(tilt); st=Math.sin(tilt)
            oscillators.append([Math.cos(ph),Math.sin(ph),Math.cos(delta),Math.sin(delta),a*ct,a*ell,-a*st,sign*speed*0.001,ct,st])
        for j in xrange(ns):
            bx=0.; by=0.; bz=0.; ex=0.; ey=0.; ez=0.
            for osc in oscillators:
                co,si,cd,sd,ax,ay,az,v,ct,st=osc
                x=ax*co; y=ay*si; z=az*co
                bx+=x; by+=y; bz+=z
                ex+=v*ct*y; ey-=v*(ct*x-st*z); ez-=v*st*y
                osc[0]=co*cd-si*sd; osc[1]=si*cd+co*sd
            # Always draw all six noise samples, irrespective of selected product.
            values=[bx+0.003*r.nextGaussian(),by+0.003*r.nextGaussian(),bz+0.003*r.nextGaussian(),ex+0.015*r.nextGaussian(),ey+0.015*r.nextGaussian(),ez+0.015*r.nextGaussian()]
            if nc==1: d.putValue(i,j,values[indices[0]])
            else:
                for k in xrange(nc): d.putValue(i,j,k,values[indices[k]])
    bu=Units.lookupUnits('nT'); eu=Units.lookupUnits('mV/m')
    description='Synthetic synchronized AC electric and magnetic waveforms. One-second packets every four seconds at 2048 Hz. Cusp turbulence, current sheets and whistler-like emissions share the orbital environment. Plane-wave E and B are related by Faraday law with illustrative phase speeds; independent sensor noise is added. Local model axes, not calibrated spacecraft coordinates.'
    d.putProperty(QDataSet.NAME,'Waveform_'+product)
    d.putProperty(QDataSet.LABEL,product+' waveform')
    d.putProperty(QDataSet.TITLE,'Synthetic Plasma Waveform '+product)
    d.putProperty(QDataSet.DESCRIPTION,description)
    d.putProperty(QDataSet.DEPEND_0,tt)
    d.putProperty(QDataSet.DEPEND_1,offsets)
    if product!='EB':
        u=bu
        if indices[0]>=3: u=eu
        d.putProperty(QDataSet.UNITS,u)
    if nc>1:
        descriptor=DDataSet.createRank2(nc,0)
        for k in xrange(nc):
            idx=indices[k]; u=bu
            if idx>=3: u=eu
            descriptor.putProperty(QDataSet.NAME,k,names[idx])
            descriptor.putProperty(QDataSet.LABEL,k,names[idx])
            descriptor.putProperty(QDataSet.TITLE,k,'Synthetic '+names[idx]+' waveform')
            descriptor.putProperty(QDataSet.DESCRIPTION,k,description)
            descriptor.putProperty(QDataSet.UNITS,k,u)
        d.putProperty(QDataSet.BUNDLE_2,descriptor)
    return d
