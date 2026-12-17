/* Desktop Unicorn only. Pure selector, arguments contain two native lookup
 * results. The second probe uses an isolated request copy for Z30 type 10.
 * Do not change the movie request used by other consumers. */
unsigned select_record(unsigned type, unsigned active, unsigned original, unsigned other){
 if(!active || type!=6) return original;
 if((original==12 || original==13) && other==original+8) return other;
 return 0xffff;
}
