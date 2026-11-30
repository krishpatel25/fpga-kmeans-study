"""Add execution notes below the team's original proposal without covering a slide."""
from pathlib import Path
import sys
import fitz

here=Path(__file__).resolve().parent
src=Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/"Downloads/Project Proposal Slide Deck.pdf"
notes={
  2:"The study times a fixed 1,000 Lloyd passes so every design performs the same work. Time to convergence is outside the reported comparison.",
  3:"Each packed point occupies 32 B. All points total 256 KiB. We deliberately stream points from DDR every pass. We rank hardware cost by the maximum DSP, BRAM, FF or LUT percentage and report each resource separately.",
  8:"Our PL kernel reads a contiguous input buffer through an AXI master, keeps partials locally, and returns final centers and cluster distortions. The host verifies the results using an integer reference.",
  9:"We retained the Lab 3 packaging and board flow. A two-block stream overlaps loading and computation. Each lane has private sums. The final update shares one divider.",
 10:"We archived the full grid, then focused on 1, 2, 4 and 8 point lanes. We also swept buffer capacity and legal platform clock targets. Per lane tuple we select the lowest estimated latency among passing builds.",
 11:"All 2,100 original lane, buffer and clock combinations were attempted. Eighty lane tuples remain in the focused study. Seventy-five passed at a 1,024-point buffer. Timeouts retain unknown feasibility.",
 12:"The sweep uses fixed work and checks centers and distortions. Multiple selected designs were routed and timed on the same Ultra96-V2. The remaining feasible tuples have HLS estimates.",
 13:"The implementation uses Vitis HLS 2023.2. The correctness reference reproduces the fixed-point scaling, integer division, tie rule and empty-cluster behavior of the accelerator.",
 14:"Point lanes help most when distance arithmetic dominates. At the fastest streaming settings, the measured ranking reverses. The same-board pure point-scaling and residency controls test these explanations separately.",
 15:"The original 54.6 microsecond calculation applies to an ideal single-lane distance stage at 150 MHz for one pass. The full kernel includes streamed point reads, reductions, updates and 1,000 passes.",
 16:"Actual 16-bit coordinates use 2 B each, giving 262,144 B per pass. We measured the matched loader rate on the same board. The read-only reference includes its own scheduling and checksum computation.",
 17:"The work progressed from reference and board bring-up to the lane/clock/buffer sweep, routed finalist comparisons, then independent loader and cached-prefix controls. The board phase expanded beyond the one initially selected winner.",
 18:"We used a fixed Pendigits subset with deterministic initial centers. Small synthetic cases test arithmetic, ties, empty clusters and batch tails. Hardware trials share the same dataset, initialization and iteration count."
}
with fitz.open(src) as original,fitz.open() as out:
    assert len(original)==18 and "Suchir" in original[0].get_text()
    for page_num,page in enumerate(original,1):
        width,height=page.rect.width,page.rect.height
        note=notes.get(page_num)
        dest=out.new_page(width=width,height=height+65)
        if page.get_contents():
            dest.show_pdf_page(fitz.Rect(0,0,width,height),original,page_num-1)
        if note:
            dest.draw_line((22,height+3),(width-22,height+3),width=1.2,color=(.54,.15,.13))
            dest.insert_text((24,height+17),"EXECUTION NOTE",fontsize=9,fontname="hebo",color=(.54,.15,.13))
            room=dest.insert_textbox(fitz.Rect(24,height+22,width-24,height+62),note,
                                     fontsize=10.1,fontname="helv",color=(.28,.12,.11))
            assert room>=0,(page_num,room)
    out.save(here/"marked_proposal.pdf",garbage=4,deflate=True)
with fitz.open(here/"marked_proposal.pdf") as written:
    assert len(written)==18
    assert sum("EXECUTION NOTE" in p.get_text() for p in written)==len(notes)
