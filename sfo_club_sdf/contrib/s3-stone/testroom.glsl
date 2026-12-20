// floor + ceiling only, for stone look-dev (contrib/s3-stone/stone_test.json)
void map_testroom(vec3 p, inout vec2 res){ addObj(res, p.z, float(M_CARPET_GREY)); addObj(res, 3.12-p.z, float(M_ACOUSTIC)); }
