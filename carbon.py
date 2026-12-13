"""AlgoCore carbon futures research | Python 3.10+"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Weekly threshold, lower and upper ten-session bounds for each side.
RULES = {
    "Global Carbon": ((.02, -.07, .04), (-.07, .01, .09)),
    "EUA": ((.03, .01, .03), (0., -.11, .05)),
}
SHEETS = ["Global Carbon Index WEEKLY", "ICE EUA Index WEEKLY"]


def replay(close, market, calendar_reset=False):
    if len(close)<18 or close.index.has_duplicates or not close.index.is_monotonic_increasing:
        raise ValueError("Use at least 18 distinct dates in increasing order")
    if not np.isfinite(close).all() or close.min()<=0:
        raise ValueError("Expected positive, complete closes")
    dates = close.index
    # Excel WEEKNUM with Sunday start and January 1 in week one.
    week = np.array([(d.dayofyear-1+(d.replace(month=1,day=1).weekday()+1)%7)//7+1 for d in dates])
    reset = np.r_[False, False, True, week[3:]>week[2:-1]]
    if calendar_reset:
        periods = dates.to_period('W-SAT')
        reset[3:] = periods[3:] != periods[2:-1]
    r = close.pct_change().fillna(0.)
    out = pd.DataFrame({"Price return":r,"Reset":reset},index=dates)
    for side,sign,(threshold,lower,upper) in zip(["Short","Long"],[-1,1],RULES[market]):
        raw = sign*r.copy()
        raw.iloc[:7] = 0.
        wtd = raw.groupby(reset.cumsum()).cumsum()
        cutoff = np.where(np.arange(len(r))>=17,threshold,0.)
        first = (~reset) & (wtd.shift(1)>=cutoff)
        candidate = raw.where(first,0.)
        trailing = candidate.shift(1).rolling(10).sum()
        eligible = first & trailing.between(lower,upper)
        eligible.iloc[:11] = False
        out[side+" weight"] = sign*eligible.astype(int)
        out[side+" return"] = raw.where(eligible,0.)
    out["Net"] = out["Long weight"]+out["Short weight"]
    out["Model return"] = out["Net"]*r
    for name in ["Model","Price"]:
        level = 100*(1+out[name+" return"]).cumprod()
        out[name] = level
        out[name+" DD"] = level/level.cummax()-1
    return out


def inputs(path):
    if not path:
        rng = np.random.default_rng(732)
        return {m:pd.DataFrame({"Close":100*np.exp(rng.normal(0,.025,800).cumsum())},
                index=pd.bdate_range("2020-01-01",periods=800)) for m in RULES}
    if path.lower().endswith(".csv"):
        df = pd.read_csv(path,parse_dates=["Date"])
        return {m:df.loc[df.Market==m].set_index("Date")[["Close"]] for m in RULES}
    sheets = pd.read_excel(path,sheet_name=SHEETS,usecols="A:Y",engine="openpyxl")
    result = {}
    for market,sheet in zip(RULES,SHEETS):
        frame = sheets[sheet].dropna(subset=[sheets[sheet].columns[0]]).copy()
        frame.index = pd.DatetimeIndex(frame.iloc[:,0])
        frame.rename(columns={frame.columns[1]:"Close"},inplace=True)
        result[market] = frame
    return result


def analyze(data):
    results, stats = {}, []
    for market,df in data.items():
        close = df.Close.astype(float)
        o = replay(close,market)
        if df.shape[1]==25:
            for col,key in [(20,"Model return"),(22,"Model"),(23,"Price"),(24,"Model DD")]:
                np.testing.assert_allclose(o[key],df.iloc[:,col].fillna(0).astype(float),atol=1e-7,rtol=0)
        np.testing.assert_allclose(o["Model return"],o["Short return"]+o["Long return"])
        shock = close.copy()
        shock.iloc[-1] *= 1.1
        assert replay(shock,market).Net.equals(o.Net)
        alt = replay(close,market,True)
        o["Calendar model"] = alt.Model
        results[market] = o
        stats.append([market,o.index[0],o.index[-1],len(o)-1,o.Model.iloc[-1]/100-1,
                      o.Price.iloc[-1]/100-1,o["Model DD"].min(),o["Price DD"].min(),
                      int((o.Net!=0).sum()),int((o.Net!=alt.Net).sum()),alt.Model.iloc[-1]/100-1])
    return results,pd.DataFrame(stats,columns=["Market","Start","End","Intervals","Model return","Price return",
        "Model DD","Price DD","Net active","Changed positions","Calendar return"]).set_index("Market")


def export(results,summary,label):
    teal,navy,orange = "#007C75","#1A334F","#BC592C"
    fig,axes = plt.subplots(2,2,figsize=(13,8))
    fig.subplots_adjust(left=.08,right=.965,top=.79,bottom=.13,wspace=.22,hspace=.48)
    fig.text(.065,.92,"Carbon futures   /   Weekly risk filters",fontsize=23,color=navy,weight="bold")
    fig.text(.065,.86,label+"     •     GROSS SIMULATION     •     SEPARATE TEST WINDOWS",color=teal,weight="bold")
    for i,(market,o) in enumerate(results.items()):
        for j,title in enumerate(["Growth of 100","Drawdown (%)"]):
            ax=axes[i,j]
            ax.set_title(market+"   /   "+title,loc="left",color=navy,weight="bold",pad=10)
            for name,color in [("Price",navy),("Model",teal),("Calendar model",orange)]:
                if j and name=="Calendar model":
                    continue
                ax.plot(o.index,100*o[name+" DD"] if j else o[name],label=name,color=color,
                        lw=1.5,ls="--" if name=="Calendar model" else "-")
            ax.grid(axis="y",alpha=.2)
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0,labelsize=9)
            ticks=o.index[np.linspace(0,len(o)-1,5).astype(int)]
            ax.set_xticks(ticks, ticks.strftime("%b %y"))
            if not j:
                ax.legend(frameon=False,fontsize=8,loc="upper left")
    fig.text(.065,.035,"Calendar model resets at actual Sunday week boundaries. Price tracks the supplied closes. Trading costs and roll adjustments excluded.",color=navy,fontsize=10)
    fig.savefig("carbon_charts.png",dpi=150)
    plt.close(fig)
    summary.to_csv("summary.csv")
    with pd.ExcelWriter("Carbon_Review.xlsx",engine="xlsxwriter",datetime_format="yyyy-mm-dd") as writer:
        for name,frame in {"Overview":summary,**results}.items():
            frame.to_excel(writer,sheet_name=name)
            sheet=writer.sheets[name]
            sheet.freeze_panes(1,1)
            sheet.set_column(0,0,20)
            for j,col in enumerate(frame.columns,1):
                fmt="0.00%" if col.endswith(("return","DD")) else "#,##0.00"
                sheet.set_column(j,j,20,writer.book.add_format({"num_format":fmt}))
            if name=="Overview":
                sheet.write("A5",label)
                sheet.write("A6","Changed positions counts differences in net exposure under the alternative weekly reset.")
                sheet.insert_image("A8","carbon_charts.png",{"x_scale":.53,"y_scale":.53})


if __name__=="__main__":
    path=sys.argv[1] if len(sys.argv)>1 else None
    results,summary=analyze(inputs(path))
    print(summary.T)
    export(results,summary,"LOCAL DATA" if path else "SYNTHETIC DEMO")
