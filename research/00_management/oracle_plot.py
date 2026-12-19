import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv,sys
data=list(csv.DictReader(sys.stdin))
fig,axs=plt.subplots(3,1,figsize=(11,8),layout='constrained')
for ax,key,title in zip(axs,['tokens','api','seconds'],['Total tokens','API requests','Elapsed seconds']):
 for i,(arm,color) in enumerate(zip('ABCD',['#67758D','#0B847D','#AD591B','#5A49AC'])):
  rs=[r for r in data if r['cell'].endswith(arm)]
  y=[float(r[key]) for r in rs]
  bars=ax.bar([j+(i-1.5)*.22 for j in range(4)],y,width=.205,label=arm,color=color)
  if not i: bars[0].set_hatch('///');bars[0].set_edgecolor('white')
  ax.bar_label(bars,labels=[f'{v:,.0f}' if key!='seconds' else f'{v:.2f}' for v in y],fontsize=9,padding=3)
 ax.set_xticks(range(4),['01 / module','02 / module','04 / discover','06 / enum'])
 ax.set_ylim(0,max(float(r[key]) for r in data)*1.25)
 ax.set_title(title,loc='left',weight='bold')
 ax.spines[['top','right','left']].set_visible(False)
 ax.set_axisbelow(True);ax.grid(axis='y',alpha=.2)
fig.suptitle('Oracle B09    |    A Native     B Guidance     C Original     D Adapted     |    Hatched = incomplete',fontsize=13)
plt.rcParams['svg.fonttype']='none'
fig.savefig(sys.stdout,format='svg',metadata={'Date':None})

