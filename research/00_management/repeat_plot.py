import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import csv,sys
rs=list(csv.DictReader(sys.stdin))
assert len(rs)==48
fig,axes=plt.subplots(3,4,figsize=(14,9),sharey='row',layout='constrained')
for i,(k,title) in enumerate([('tokens','Tokens (thousands)'),('api','API requests'),('seconds','Elapsed seconds')]):
 for j,scene in enumerate(['01','02','04','06']):
  ax=axes[i,j]
  if i==0:ax.set_title(scene+'  /  '+['Module 43','Module 11','Discovery','Enum'][j],weight='bold')
  if j==0:ax.set_ylabel(title)
  for u,a in enumerate('ABCD'):
   q=[r for r in rs if r['cell']==scene+a]
   v=[float(r[k])/(1000 if i==0 else 1) for r in q]
   xs=[u-.18,u,u+.18]
   ax.plot(xs,v,color='#b4bfc6',lw=1.5)
   for l,(x,y,r) in enumerate(zip(xs,v,q)):
    ax.scatter(x,y,s=58,c=['#526987','#008676','#bb5b25'][l],marker='o' if r['completed']=='1' else 'X',zorder=4)
  ax.set_xticks(range(4),list('ABCD'))
  ax.set_xlim(-.5,3.5);ax.set_ylim(bottom=0)
  ax.spines[['top','right','left']].set_visible(False)
  ax.set_axisbelow(True);ax.grid(axis='y',alpha=.2)
fig.suptitle('Oracle B09    |    Within each arm: R1, R2, R3 (left to right)    |    X = incomplete    |    4 tasks',fontsize=15)
plt.rcParams['svg.fonttype']='none'
fig.savefig(sys.stdout,format='svg',metadata={'Date':None})

