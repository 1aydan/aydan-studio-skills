// Locate silhouettes on white without modifying source pixels.
using System;
using System.Collections.Generic;
namespace Turnaround {
 public static class Panels {
    public static int[][] Find(byte[] pixels, int w, int h, int stride, int threshold) {
        int[] counts = new int[w], top = new int[w], bottom = new int[w];
        for (int x=0;x<w;x++) top[x]=h;
        for (int y=0;y<h;y++) for (int x=0,i=y*stride;x<w;x++,i+=4) {
            if (pixels[i+3] != 255) throw new ArgumentException("Use an opaque master.");
            if (Math.Min(pixels[i], Math.Min(pixels[i+1], pixels[i+2])) > 255-threshold) continue;
            counts[x]++;
            top[x]=Math.Min(top[x],y);
            bottom[x]=Math.Max(bottom[x],y);
        }
        int gap=Math.Max(6,w/100);
        var bands=new List<int[]>();
        int first=-1,last=-1;
        for(int x=0;x<w;x++) {
            if (counts[x] < Math.Max(2,h/600)) continue;
            if (first<0) first=x;
            else if (x-last>gap) { bands.Add(new int[]{first,last}); first=x; }
            last=x;
        }
        if (first>=0) bands.Add(new int[]{first,last});
        if(bands.Count!=3) throw new ArgumentException("Detected "+bands.Count+
            " silhouette bands. Need three full bodies with clear white gutters.");
        int[][] boxes=new int[3][];
        for(int n=0;n<3;n++) {
            int l=bands[n][0],r=bands[n][1],t=h,b=-1;
            while (l>0 && counts[l-1]>0) l--;
            while (r<w-1 && counts[r+1]>0) r++;
            for(int x=l;x<=r;x++){t=Math.Min(t,top[x]); b=Math.Max(b,bottom[x]);}
            if (l<3 || t<3 || r>=w-3 || b>=h-3 || b-t<h*0.60 || r-l<w/24)
                throw new ArgumentException("Panel "+(n+1)+" is clipped, noisy or too small. Inspect edges.");
            boxes[n]=new int[]{l,t,r-l+1,b-t+1};
            if (n>0 && l-boxes[n-1][0]-boxes[n-1][2] < gap)
                throw new ArgumentException("Insufficient clear gutter.");
        }
        return boxes;
    }
 }
}
