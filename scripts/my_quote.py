"""马来西亚单件标准直邮报价，MYR，税前商品成交价口径。"""
from decimal import Decimal as D, ROUND_CEILING, ROUND_HALF_UP
import argparse

def up(n):
    return n.quantize(D('.01'),rounding=ROUND_CEILING)

def ending99(n):
    return (n-D('.99')).to_integral_value(rounding=ROUND_CEILING)+D('.99')

def quote(cost,grams,fx,commission,buyer_shipping,last_mile,extra_cny,discount_pct,paylater=False,exempt=False):
    cost,g,fx,c,b,l,e,d=map(lambda x:D(str(x)),(cost,grams,fx,commission,buyer_shipping,last_mile,extra_cny,discount_pct))
    if min(cost,g,fx)<=0 or min(b,l,e,c,d)<0 or d>=100:
        raise ValueError('核实成本、计费重、汇率、费用和折扣')
    freight=D('.06')+max(0,((g-30)/10).to_integral_value(rounding=ROUND_CEILING))*D('.08')
    fee=D('.0486' if paylater else '.0378')
    support=D(0 if exempt else '.54')
    sst=l*D('.06')
    fixed=(cost+2+e)/fx+freight+sst+support+b*fee
    net=1-c/100-fee-D('.05')
    if net<=D('.40'): raise ValueError('无法达到40%')
    target=ending99(fixed/(net-D('.40')))
    original=up(target/(1-d/100))
    if original>500: raise ValueError('超出低价商品模型，核实税费')
    money=lambda x:x.quantize(D('.01'),rounding=ROUND_HALF_UP)
    return dict(售后预留=money(target*D(".05")),跨境运费=freight,尾程服务税=money(sst),支持费=support,佣金=money(target*c/100),手续费=money((target+b)*fee),保本价=up(fixed/net),税前成交价=target,税前原价=original,预计买家含税商品价=money(target*D('1.10')),预计毛利=money(target*net-fixed))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in 'cost grams fx commission buyer_shipping last_mile discount_pct'.split():
        p.add_argument('--'+k,required=True)
    p.add_argument('--extra_cny',default='0',help='工厂到货代运费，1688默认包邮，另计固定换单送仓费2元')
    for k in ['paylater','exempt']:p.add_argument('--'+k,action='store_true')
    for k,v in quote(**vars(p.parse_args())).items():print(k,v)
