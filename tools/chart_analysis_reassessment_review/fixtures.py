"""Synthetic sources for the root-selected reassessment; no user data."""
import csv
import io
import math


def csv_bytes(columns, rows):
    buffer=io.StringIO(newline='')
    writer=csv.writer(buffer);writer.writerow(columns);writer.writerows(rows)
    return buffer.getvalue().encode()


def forest(rows=None):
    # Supplied intervals deliberately include an estimate outside its bounds.
    rows=rows if rows is not None else [
        ('Study A',.4,.1,.8),('Study A',.4,.1,.8),
        ('Outside supplied limits',2.,-.2,.7),('Negative effect',-.6,-1.,-.1),
        ('Zero-width supplied interval',0.,0.,0.)]
    return csv_bytes(('study','estimate','lower','upper'),rows)


def forest_cap(count=501):
    return forest([(f'Study {i+1}',i/100.,i/100.-.2,i/100.+.3) for i in range(count)])


def kde_units(scale=1.):
    return csv_bytes(('measure',),[(scale*(math.sin(i*.31)+i/80.),) for i in range(80)])


def kde_native_groups():
    import pyarrow as pa
    import pyarrow.parquet as pq
    table=pa.table({'measure':pa.array([0.,1.,2.,100.,101.,102.,50.,51.,52.]),
        'cohort':pa.array([None]*3+['None']*3+['']*3,type=pa.string())})
    buffer=io.BytesIO();pq.write_table(table,buffer);return buffer.getvalue()


def box_tails():
    return csv_bytes(('measure',),[(0,)]*1000+[(-10,)]*100+[(10,)]*100)


def percent_overflow():
    return csv_bytes(('panel','series','measure'),[
        ('Overflowing raw aggregate','A',1.7e308),('Overflowing raw aggregate','A',1.7e308),
        ('Overflowing raw aggregate','B',1e308),('Finite raw aggregates','A',1e307),
        ('Finite raw aggregates','B',1e307)])


def welch_groups():
    # Two constant groups give an unambiguous zero-SE pair; other pairs vary.
    return csv_bytes(('cohort','measure','partly_constant'),[
        (group,offset+math.sin(i*.71)+i*.03,7. if group=='C' else 3. if group=='B' else offset+math.cos(i*.43))
        for group,offset in (('A',0.),('B',.25),('C',1.)) for i in range(18)])


def classification(count=240):
    return csv_bytes(('predictor','second','outcome'),[
        (math.sin(i*.37)+i/count,math.cos(i*.21),
         'event' if math.sin(i*.37)+i/count+.5*math.cos(i*.21)>.5 else 'no_event')
        for i in range(count)])


def survival():
    return csv_bytes(('duration','event'),[(1,1),(1,0),(2,1),(3,0),(3,1),(4,1),(5,0),(6,1)])


def one_dimension(count=120):
    return csv_bytes(('measure',),[(math.sin(i*.7)*.1+(-2 if i<count//2 else 2),) for i in range(count)])


def empirical(count=5001,constant=False):
    return csv_bytes(('measure',),[(7 if constant else i,) for i in range(count)])
