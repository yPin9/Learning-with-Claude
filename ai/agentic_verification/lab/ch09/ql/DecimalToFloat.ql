/**
 * @name Decimal 流進 float
 * @description Decimal 值（註記為 Decimal 的參數或 Decimal(...) 呼叫）流進 float()，金額會受二進位浮點誤差影響。
 * @kind problem
 * @problem.severity error
 * @id tabsplit/decimal-to-float
 */

import python
import semmle.python.dataflow.new.DataFlow
import semmle.python.dataflow.new.TaintTracking
import semmle.python.ApiGraphs

module DecimalToFloatConfig implements DataFlow::ConfigSig {
  // source 一：型別註記寫著 Decimal 的參數；source 二：任何 Decimal(...) 建構呼叫
  predicate isSource(DataFlow::Node n) {
    exists(Parameter p |
      p.getAnnotation().(Name).getId() = "Decimal" and
      n.(DataFlow::ParameterNode).getParameter() = p
    )
    or
    n = API::moduleImport("decimal").getMember("Decimal").getACall()
  }

  // sink：內建 float() 的引數
  predicate isSink(DataFlow::Node n) {
    n = API::builtin("float").getACall().getArg(0)
  }
}

module Flow = TaintTracking::Global<DecimalToFloatConfig>;

from DataFlow::Node src, DataFlow::Node sink
where Flow::flow(src, sink)
select sink, "Decimal 值 $@ 流進了 float()。", src, src.toString()
