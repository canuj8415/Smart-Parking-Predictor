"""T6 sealed trial: tiny Transformer encoder vs LSTM (forecasting.OccupancyLSTM) vs persistence for 30-minute
occupancy forecasts on the same causal Birmingham windows as forecasting.py.

  python scripts/trial_transformer_forecast.py --smoke | --seal | --run <RUN-ID>
Fit on TRAIN; best epoch chosen on an INTERNAL validation made of the last 20% of TRAIN capture dates; report on
VALIDATION (reused DEV). Birmingham TEST is never parsed.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st

SPLIT=ROOT/'data/splits/birmingham-global-days-v1'
TRIAL=dict(prefix='T6-TRANSFORMER-FORECAST',kind='training',seed=20261126,source_ids=['SRC-DS-003'],
    hypothesis='A tiny Transformer encoder has lower 30-minute VALIDATION MAE (slots) than next-step persistence by more than 2 seed sd.',
    splits='birmingham-global-days-v1 TRAIN (last 20% of TRAIN dates = internal validation) / VALIDATION report (reused DEV); TEST unread',
    config=dict(windows='forecasting.windows_from_groups, length 6, horizon 1 step (30 min), 20-min as-of grid',seeds=[0,1,2],epochs=18,learning_rate=.003,
                batch_size=128,loss='MSE on capacity-normalised occupancy',internal_validation_fraction_of_train_dates=.2,
                transformer=dict(d_model=16,heads=2,layers=1,feedforward=32,dropout=0.,positional='learned',readout='last token'),
                lstm='forecasting.OccupancyLSTM (LSTM(3,24)+Linear+Sigmoid)',persistence='last observed occupancy',
                noise_rule='Model beats persistence only if persistence_MAE - (mean_MAE + 2 sd) > 0'),
    decision_rule=dict(checks=[dict(metric='finite_runs',op='==',value=6),dict(metric='transformer_margin_vs_persistence',op='>',value=0)],
        pass_outcome='TRANSFORMER_BEATS_PERSISTENCE_ON_DEV: report as reused-DEV result; a claim needs a fresh sealed holdout',
        fail_outcome='TRANSFORMER_NOT_BETTER_THAN_PERSISTENCE: report negative result honestly; persistence stays the reference'),
    code=['scripts/trial_transformer_forecast.py','src/smart_parking/brief_torch.py','src/smart_parking/forecasting.py','src/smart_parking/sealed_trial.py'],
    inputs=lambda:{'train':[SPLIT/'train.csv'],'validation':[SPLIT/'validation.csv']},
    scope='Birmingham historical car-park counts, reused DEV validation days; not Singapore live, not camera occupancy',
    limitations=['VALIDATION days were used in earlier forecasting studies (reused DEV)','Derived 30-min causal grid','Approximate capacity-normalised cross-entity model','3 seeds'],
    registry=dict(run_type='Sealed brief-gap trial T6: Transformer vs LSTM vs persistence forecast (reused DEV)',
                  architecture='Transformer encoder d16 h2 L1; LSTM(3,24)',optimizer='Adam',learning_rate=.003,epochs=18,batch_size=128))


def windows(ctx):
    if ctx.smoke:
        rng=np.random.default_rng(0);make=lambda n,day:[dict(x=rng.random((6,3)).tolist(),y=float(rng.random()),baseline=float(rng.random()),capacity=100,
                                                              origin=f'2016-10-{day:02d}T08:00:00') for _ in range(n)]
        return dict(train=make(40,1)+make(40,2)+make(20,3),validation=make(30,9))
    from smart_parking.brief_torch import birmingham_windows
    return birmingham_windows(('train','validation'))


def execute(protocol,out,ctx):
    import torch
    from smart_parking.brief_torch import TinyTransformerForecaster,train_regressor
    from smart_parking.forecasting import OccupancyLSTM,tensors
    torch.set_num_threads(4);cfg=dict(protocol['config'])
    if ctx.smoke:cfg.update(epochs=2)
    w=windows(ctx);days=sorted({r['origin'][:10] for r in w['train']});cut=days[int(len(days)*(1-cfg['internal_validation_fraction_of_train_dates']))]
    fit=[r for r in w['train'] if r['origin'][:10]<cut];internal=[r for r in w['train'] if r['origin'][:10]>=cut]
    if min(len(fit),len(internal),len(w['validation']))<10:raise ValueError('Too few windows')
    xf,yf=tensors(fit);xi,yi=tensors(internal);xv,yv=tensors(w['validation'])
    cap=np.array([r['capacity'] for r in w['validation']]);actual=yv.numpy()
    persistence=float(np.mean(np.abs(np.array([r['baseline'] for r in w['validation']])-actual)*cap))
    tc=cfg['transformer'];builders=dict(transformer=lambda:TinyTransformerForecaster(3,tc['d_model'],tc['heads'],tc['layers'],tc['feedforward'],6),lstm=OccupancyLSTM)
    results={};finite=0;curves={}
    for name,build in builders.items():
        maes=[];curves[name]=[]
        for seed in cfg['seeds']:
            torch.manual_seed(seed);model,c=train_regressor(build(),xf,yf,xi,yi,epochs=cfg['epochs'],learning_rate=cfg['learning_rate'],
                                                             batch_size=cfg['batch_size'],seed=seed,check=ctx.check)
            with torch.inference_mode():pred=model(xv).numpy()
            mae=float(np.mean(np.abs(pred-actual)*cap));maes.append(mae);curves[name].append(c);finite+=int(np.isfinite(mae))
        results[name]=dict(validation_mae_slots_mean=float(np.mean(maes)),validation_mae_slots_sd=float(np.std(maes)),per_seed=maes,
                           parameters=sum(p.numel() for p in build().parameters()))
    margin=lambda n:persistence-(results[n]['validation_mae_slots_mean']+2*results[n]['validation_mae_slots_sd'])
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(10,3.6));names=['persistence','lstm','transformer']
    ax[0].bar(names,[persistence,results['lstm']['validation_mae_slots_mean'],results['transformer']['validation_mae_slots_mean']],
              yerr=[0,results['lstm']['validation_mae_slots_sd'],results['transformer']['validation_mae_slots_sd']],capsize=6,color=['grey','tab:blue','tab:orange'])
    ax[0].set(title='30-min VALIDATION MAE (slots), reused DEV',ylabel='MAE slots')
    for name,colour in (('lstm','tab:blue'),('transformer','tab:orange')):
        for c in curves[name]:ax[1].plot([h['epoch'] for h in c],[h['internal_validation_mse'] for h in c],color=colour,alpha=.7)
    ax[1].set(title='Internal-validation MSE (TRAIN-derived dates)',xlabel='epoch',yscale='log')
    fig.tight_layout();fig.savefig(out/'forecast_comparison.png',dpi=120);plt.close(fig)
    st.write_json(out/'curves.json',curves)
    gate=dict(finite_runs=finite,transformer_margin_vs_persistence=float(margin('transformer')),lstm_margin_vs_persistence=float(margin('lstm')),
              persistence_mae_slots=persistence,transformer_mae_slots=results['transformer']['validation_mae_slots_mean'],lstm_mae_slots=results['lstm']['validation_mae_slots_mean'])
    return dict(gate=gate,metrics=dict(results=results,persistence_mae_slots=persistence,windows=dict(fit=len(fit),internal_validation=len(internal),validation=len(w['validation'])),
                                       internal_validation_from_date=cut))


if __name__=='__main__':st.cli(TRIAL,execute)
