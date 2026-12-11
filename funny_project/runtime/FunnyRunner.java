import java.lang.reflect.*;
import java.util.*;
public final class FunnyRunner {
    private String text; private int p;
    private FunnyRunner(String text) { this.text=text; }
    private void ws() { while (p<text.length() && Character.isWhitespace(text.charAt(p))) p++; }
    private Object value() {
        ws(); if(p>=text.length()) throw new IllegalArgumentException("missing JSON value");
        char c=text.charAt(p);
        if(c=='[') {
            p++; List<Object> out=new ArrayList<Object>(); ws();
            if(p<text.length() && text.charAt(p)==']') {p++; return out;}
            while(true) {
                out.add(value()); ws(); if(p>=text.length()) throw new IllegalArgumentException("unterminated array");
                c=text.charAt(p++); if(c==']')return out;
                if(c!=',')throw new IllegalArgumentException("expected comma");
            }
        }
        if(text.startsWith("true",p)) {p+=4;return Boolean.TRUE;}
        if(text.startsWith("false",p)) {p+=5;return Boolean.FALSE;}
        int start=p; if(c=='-')p++;
        int digits=p; while(p<text.length() && Character.isDigit(text.charAt(p)))p++;
        if(p==digits)throw new IllegalArgumentException("integer/bool/array expected");
        return Integer.valueOf(text.substring(start,p));
    }
    private static String json(Object x) {
        if(x instanceof ImmutableIntArray)return Arrays.toString(((ImmutableIntArray)x).toArray());
        if(x instanceof int[])return Arrays.toString((int[])x);
        return String.valueOf(x);
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=3)throw new IllegalArgumentException("CLASS FUNCTION JSON_ARGS");
        FunnyRunner r=new FunnyRunner(args[2]);Object parsed=r.value();r.ws();
        if(r.p!=r.text.length() || !(parsed instanceof List))throw new IllegalArgumentException("JSON list required");
        List<?> values=(List<?>)parsed; Method found=null;
        for(Method m:Class.forName(args[0]).getDeclaredMethods())
            if(m.getName().equals(args[1])) {found=m;break;}
        if(found==null)throw new IllegalArgumentException("unknown function");
        Class<?>[] ts=found.getParameterTypes();if(ts.length!=values.size())throw new IllegalArgumentException("argument count");
        Object[] actual=new Object[ts.length];
        for(int i=0;i<ts.length;i++) {
            Object v=values.get(i);
            if(ts[i]==ImmutableIntArray.class) {
                if(!(v instanceof List))throw new IllegalArgumentException("expected int array");
                List<?> a=(List<?>)v; int[] data=new int[a.size()];
                for(int j=0;j<data.length;j++) {if(!(a.get(j) instanceof Integer))throw new IllegalArgumentException("expected int");data[j]=(Integer)a.get(j);}
                actual[i]=ImmutableIntArray.copyOf(data);
            } else {
                if(ts[i]==int.class && !(v instanceof Integer) || ts[i]==boolean.class && !(v instanceof Boolean))
                    throw new IllegalArgumentException("argument type");
                actual[i]=v;
            }
        }
        try {System.out.println(json(found.invoke(null,actual)));}
        catch(InvocationTargetException e) {Throwable c=e.getCause();c.printStackTrace(System.err);System.exit(1);}
    }
}
