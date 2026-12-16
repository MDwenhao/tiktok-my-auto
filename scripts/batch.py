"""离线计算，不触碰店铺。"""
import json
import sys
from decimal import Decimal as D, ROUND_CEILING
from my_quote import quote

def num(x):
    v=D(str(x))
    if not v.is_finite() or v<=0:
        raise ValueError('请输入有限正数')
    return v

def batch(data):
    common={k:data[k] for k in ('fx','buyer_shipping','last_mile','discount_pct')}
    for k in ('paylater','exempt'):
        if type(data.get(k,False)) is not bool:
            raise ValueError(k)
        common[k]=data.get(k,False)
    if not data['skus']:
        raise ValueError('缺少规格')
    result={}
    for row in data['skus']:
        key=row['sku'].strip()
        if not key or key in result:
            raise ValueError('规格为空或重复')
        try:
            if not row['source'].strip() or not isinstance(row['cm'],list) or len(row['cm'])!=3:
                raise ValueError('缺包装数据来源或三边')
            for x in row['cm']:
                num(x)
            if not isinstance(row['prices'],list) or not row['prices']:
                raise ValueError('缺采购价')
            cost=max(map(num,row['prices']))
            g=num(row['grams'])
            q=quote(cost,g,commission=row['commission'],extra_cny=0,**common)
            result[key]=dict(采购元=cost,实重克=g,计费档克=(g/10).to_integral_value(rounding=ROUND_CEILING)*10,出处=row['source'],**q)
        except (KeyError,ValueError,ArithmeticError,AttributeError,TypeError) as exc:
            result[key]={'暂停定价':str(exc)}
    return result

if __name__=='__main__':
    out=batch(json.load(sys.stdin,parse_float=D))
    print(json.dumps(out,ensure_ascii=False,default=str,indent=2))
    sys.exit(int(any('暂停定价' in v for v in out.values())))
