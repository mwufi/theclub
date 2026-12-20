// Shared material ids that several modules use (owned by the woods/textiles piece, S5).
// Other modules reference these names; modules/woods.glsl implements them in mat_woods().
#define W_OAK_SLAT      401   // acoustic slat strips (slat partition, end wall, slat-clad end)
#define W_FELT_BACK     402   // black felt behind the slats
#define W_TEAK_LATTICE  403   // orange-brown satin veneer of the triangle lattice
#define W_WALNUT_DESK   404   // desk top veneer
#define W_OAK_CABINET   405   // credenza / bench body veneer
#define W_LVP_FLOOR     406   // wood-look vinyl plank floor
#define W_CARPET_GREY   407   // grey mottled loop carpet tile
#define W_EDGE_STRIP    408   // black rubber carpet/LVP transition strip
#define W_BENCH_TOP     409   // black bench top (upholstery / solid surface)
#define W_BASE_BLACK    410   // black wall base / toe kick
#define WOODS_SLAT_ID(k) (420 + ((k) & 31))   // per-slat oak tone variants 420..451 (S5); woods.glsl keeps an #ifndef copy
