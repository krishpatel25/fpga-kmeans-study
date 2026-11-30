from pathlib import Path
s=Path('experiments/clock_buffer_grid/src/lloyds_algorithm_top.cpp')
text=s.read_text().replace('typedef data_type point_block[BUFFER_POINTS];','''typedef data_type point_block[BUFFER_POINTS];
static const unsigned RESIDENT = N / 4;
static_assert(RESIDENT % BUFFER_POINTS == 0, "Use whole resident blocks");
static data_type resident_points[RESIDENT];''')
a='load_point_batch(batch,data,offset,total-offset<BUFFER_POINTS ? total-offset : BUFFER_POINTS);'
assert text.count(a)==1
text=text.replace(a,'''unsigned count = total-offset < BUFFER_POINTS ? total-offset : BUFFER_POINTS;
        if (offset < RESIDENT) {
            copy_cached: for (unsigned i=0; i<count; ++i) {
                #pragma HLS pipeline II=1
                #pragma HLS loop_tripcount min=1 max=BUFFER_POINTS
                batch[i] = resident_points[offset+i];
            }
        } else {
            load_point_batch(batch,data,offset,count);
        }''')
a='    data_type output[K];'
assert text.count(a)==1
s.write_text(text.replace(a,'''    #pragma HLS bind_storage variable=resident_points type=ram_1p impl=bram
    unsigned resident_count = n+1 < RESIDENT ? n+1 : RESIDENT;
    preload_prefix: for (unsigned i=0; i<resident_count; ++i) {
        #pragma HLS pipeline II=1
        #pragma HLS loop_tripcount min=1 max=RESIDENT
        resident_points[i]=data[i];
    }
'''+a))
h=Path('kmeans_host/main.cpp')
s=h.read_text()
a=s.index('        std::printf("Expected point reads:'); b=s.index('        std::printf("Input points:',a)
h.write_text(s[:a]+'''        std::printf("Logical DDR point bytes over %d iterations with resident prefix: %zu\\n", L,
                    points.size()*sizeof(int16_t)/4 + (points.size()*sizeof(int16_t)*3/4)*L);
'''+s[b:])
