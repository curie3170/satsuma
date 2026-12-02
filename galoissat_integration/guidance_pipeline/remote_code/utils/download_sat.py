import os
import requests
import lzma  # used for decompressing .xz files
import shutil

# 1. List of target SAT instances (examples extracted from the image)
instances = [
    "04ded94454830d4ea960327e8b91f5a3-mdp-28-14-sat",
    "04e219c640ed59dc68ea2d50493de5b5-mp1-Nb5T15",
    "05c8e94aaee86390eaf6e68dd3ec3570-noL-11-2.sanitized",
    "0876c518e5653369e20fb1ee0bb8db40-mp1-klieber2017s-0500-023-t12",
    "089f909e37b3ef0c4d90687f7e22b68f-simon-r18-0.sanitized",
    "08ccc34df5d8eb9e9d45278af3dc093d-simon-r16-1.sanitized",
    "093fa3ff9f7bc9979c43f9d2310ac21d-128_125.sanitized",
    "09b61bbf19748094a7d896aac314ab36-x9-12063.sat.sanitized",
    "09c1b79b1cfe3522364fe60aef780703-x9-12092.sat.sanitized",
    "0a27eb7c16c1e69ff4d087d217ac89cb-noL-11-0.sanitized",
    "0bad2ce307bf5b68db26fa34e252c9d4-af-synthesis_stb_50_100_4_sat",
    "0cace8a29a1d6b225a8da561d35e8f5a-lru_10.sanitized",
    "0cfe9c90d3a51435a5e4dba7634b882f-g2-ak128boothbg2msisc",
    "0d3fcbb89bfb8e821058ba3ea4284de1-j3045_10_gmto_b",
    "0d81711a3d73c828e8c6e12607eda82d-noL-11-20.sanitized",
    "0fa9521ff633b27be11525a7b0f7d8b6-jgiraldezlevy.2200.9086.08.40.41",
    "1009c791cee542cdf19651fe25e6881a-summle_X4053_steps8_I1-2-2-4-4-8-25-100",
    "11cc532ecddfb10a47e0a869b4867c1b-Break_triple_20_36.xml",
    "12b4a08e412a3bffb513ca65639c7c69-Folkman-175-7416734.sanitized",
    "13ae2628d8e113db1786dba41a65fe38-x9-10027.sat.sanitized",
    "1427381a809c64c721838894ece6756d-shuffling-2-s25242449-of-bench-sat04-727.used-as.sat04-753",
    "14e4cfcf0d83b2185fad41684d00d4dc-x9-12035.sat.sanitized",
    "1507d9812624b3e0eaf15e40100be020-x9-12014.sat.sanitized",
    "16c27d738cb45b766b8823ca4f428cf0-rbsat-v760c43649gyes7",
    "16c5482d8e658b54e20d59cfd4b1d588-two-trees-511v.sanitized",
    "170b13af977e962321c493544b2bd0a9-circuit_48in64out_with_800gates_4in4out_dist128_seed4.sanitized",
    "195852083a05edee1902233698eec14a-x9-11077.sat.sanitized",
    "1afa2d7a3d817c3149da432eece66da8-worker_550_550_550_0.3",
    "1e3c3e8d349759b8b482a6f2721762c4-apn-sbox5-cut3-symmbreak",
    "207b28c3cefc55b143259222cbfd4962-pcmax-scheduling-m37-28831-324346-SAT.sanitized",
    "210fe1c0ffefde5bcd03d59b1efa6984-32_325.sanitized",
    "22b4cf412c811872d6ba5078106aeb6c-j3037_10_rggt_b",
    "26254890fa7107f85242ec9190da2a7a-002",
    "26b648475cfd06695a17ac95f4469744-128_75.sanitized",
    "282a02a1743eb47c6b340e52ecce40a2-lru_6.sanitized",
    "2a15a30186afdad41a49c5c5366d01be-Timetable_C_392_E_62_Cl_26_S_28",
    "2b032f8a8976a302ad125eb50a3e8445-1-ZC-512-K-60.sanitized",
    "2b043efb4bde6d83f7c95a8e8e2d7bf8-simon-r21-0.sanitized",
    "2fcd8533eba981967292f1b6e41f7433-simon-r20-0.sanitized",
    "303480ca7e8322d771c94caf4ebd4e95-circuit_48in64out_with_700gates_4in4out_dist128_seed1.sanitized",
    "30f0db845937bbda3ffde60e5ed4cb3f-Folkman-190-66337703.sanitized",
    "3129198788f182ce6955b18aa3c7e61e-simon-r24-1.sanitized",
    "31e788a12ddc8b43ec20e77d53abaa23-pcmax-scheduling-m40-26287-324155-SAT.sanitized",
    "334aa882de28856fc8c75885285d2a3c-HCP-446-105",
    "3593875d75d6e836a3ac328c5426c1b5-Break_18_32.xml",
    "37ca184832fc6fa43a22ae900f1756a2-circuit_32in32out_with_350gates_6in6out_dist64_seed1.sanitized",
    "396fd56f3fd7b85afbba4254ea6e746c-circuit_32in32out_with_80gates_7in7out_dist128_seed1.sanitized",
    "3988a60c6e93167763c6fd2a347d5859-Break_08_24.xml",
    "3a75ad246dbc750a7391ad887c5b0835-x9-11093.sat.sanitized",
    "3bf8ba6bb4e4ea9ad08b1b058661ba2e-summle_X4044_steps7_I1-2-2-4-4-8-25-100",
    "3ed56242f55e3653dbceeb4a70221787-rbsat-v945c61409gyes9-sc2009",
    "4073757aae06fc2b50c043f088b132b4-simon-r19-1.sanitized",
    "41f4cb4992a481c9d43e2e1a4e2349ac-sgen1-sat-180-100",
    "43e492bccfd57029b758897b17d7f04f-pb_300_09_lb_07",
    "44c25de7963c45e92a2407ad839f6e8b-Break_20_72.xml",
    "45a09efb026036ff4b8d19024a7563a9-fermat-931960058139995587",
    "461df1a7056560279d532bc2743022b6-Folkman-185-75415683.sanitized",
    "47e1ada0070708c2953d322c06aea00d-noL-11-8.sanitized",
    "50019e4419d48196bb4b95933a8b5030-noL-11-14.sanitized",
    "511a2d81661a185c2115daec42270dec-circuit_32in32out_with_500gates_6in6out_dist64_seed1.sanitized",
    "52aaf653a79ca14fa1127cda32aa94ce-noL-11-10.sanitized",
    "5432e4dd44480fadbd66647db1750c80-pcmax-scheduling-m24-24102-255206-SAT.sanitized",
    "543e67dd5abc272c37775b1b742a1d9a-qwh.60.1728.shuffled-as.sat03-1659",
    "54c2da6d387a6f5ad6e014ae4d4decfc-x9-10038.sat.sanitized",
    "5690b9b0380aa9508699e56cae5918b5-170058440",
    "576ebc1333f2c466c2dec98792721e1f-j3037_9_rggt_b",
    "5865fb9a6575d2ae6542c36ab96646a9-x9-11088.sat.sanitized",
    "59825ed96dc3bbdbd8789a4870b323ec-hcp_CP18_18",
    "5b5dfab02ce5c12a50be3bc7d7cc42c7-pcmax-scheduling-m15-2352-13561-SAT.sanitized",
    "5e1c11b77cdf3717b81b957120f0f477-x9-12001.sat.sanitized",
    "5e5fe73a2e0ffc8e19873298566919fb-rbsat-v760c43649gyes3",
    "5ea72bcdccc86bd1a924029f7b81aec5-atco_enc1_opt1_10_15",
    "5ee7de2bd112aa39485e79c9d487bf8f-simon-r23-1.sanitized",
    "634a271f5fe339007a186539d615e92f-noL-11-4.sanitized",
    "65c5a5d228ec5e52d1a72f918086f584-32_100.sanitized",
    "695e287a447fcdd924985a6e73057a38-rbsat-v1150c84314gyes1",
    "6969c86fbc5814332ab8615031334fa8-asconhashv12_opt64_H11_M2-fCHjS2L0du5_m2_4.c",
    "697c96ac45534726c7dbd96faa11a86a-x9-11094.sat.sanitized",
    "6f7a0e1cf94b6b26eafc08a827a692ce-circuit_64in64out_with_64gates_8in5out_dist256_seed1.sanitized",
    "6fc528fc3d0fd5a2c50992feb8bf0357-pcmax-scheduling-m24-17855-226744-SAT.sanitized",
    "7083b70c1976162e2693d7a493717ffd-battleship-14-26-sat",
    "70bfbd054dc9ffd394fab32845b492d3-circuit_32in32out_with_100gates_7in7out_dist64_seed2.sanitized",
    "70ef2b6bdc4101a0e35cf3d165571fe3-qwh.50.1250.shuffled-as.sat03-1655",
    "71a3dd6156463c0c55c4b38394faa753-af-synthesis_stb_50_120_4_sat",
    "71ec94c233016219e12d671594dc88e5-circuit_32in32out_with_70gates_7in7out_dist128_seed1.sanitized",
    "72c0d81e16d91bcaed808efcde2e5069-Folkman-175-1251868.sanitized",
    "7429e380834066c206394139c9e1e17d-af-synthesis_stb_50_100_9_sat",
    "74f145bb935650f5c982d7eec6967945-pcmax-scheduling-m43-38782-385402-SAT.sanitized",
    "773f3bd29e202ff700d8b5b459857a2c-Folkman-175-9054056.sanitized",
    "77b7f7bbf75faaee28f473b9941de103-Folkman-185-19924337.sanitized",
    "79b9e24dd9af185dbec18c9b0a32b1e2-g2-slp-synthesis-aes-top30",
    "7ac7fabd8c078aea420087a0c80e5563-circuit_32in32out_with_400gates_6in6out_dist64_seed1.sanitized",
    "7cbc3ce2052ba7c5b501f75af58ab3c4-simon-r22-1.sanitized",
    "7e1d279559b202016e5797901e731a39-simon-r25-0.sanitized",
    "812926407774771b3bd9885f7bfa4841-lru_9.sanitized",
    "83b330c934d6dd35d56e1b1ca3638b3c-j3037_1_mdd_b",
    "84c6d7e4a18aacf166105aaa3cd6e3de-128_100.sanitized",
    "88e89266e58f1f125ebc4e0f66e2c060-32_200.sanitized",
    "8942dca5dc0876fc3f723f738d72de1c-circuit_32in32out_with_64gates_8in6out_dist128_seed2.sanitized",
    "897acc1858ce0887f286aba5c0d56d71-Nb13T165",
    "8b18bb75459a4161633ba2a3c8ee183e-x9-11062.sat.sanitized",
    "8b31606e10656ff7eb2936262b647443-stable-300-0.1-20-98765432130020",
    "8e720686372c5037f30b4fc7b1c71d48-constraints_17_0.4_1.sanitized",
    "8ffd718f763ed7a3f691cf46e57f8d98-mdp-32-10-sat",
    "91e0db01b254eb78f6643328045bfeb9-sted5_0x1e3-20",
    "9276ce38c625b2d00de247f8588f1542-combined-crypto1-wff-seed-102-wffvars-500-cryptocplx-31-overlap-2",
    "994783ef4ed3a0366842e1b6f9128a6f-noL-11-6.sanitized",
    "9d9c4fa425282759eb9e98b82fb5f56e-x9-12087.sat.sanitized",
    "9dcbf221b8d2bb01f30bcca283f3608d-EDP3-11000",
    "9e6c2e7b0d6f58e449716deb9305525a-circuit_32in32out_with_96gates_7in7out_dist128_seed1.sanitized",
    "9e85aad5707405fb349c6c5548040cf4-pcmax-scheduling-m35-32274-371389-SAT.sanitized",
    "a08e66296d00f480e9ccadd79fa8b904-j3045_4_gmto_b",
    "a14d9ee17051ec08a4334ba43089502c-64_200.sanitized",
    "a38affaa741c958fc32769d5fe89b06c-frb65-12-2.used-as.sat04-874",
    "a45a0358685867bd4f1c7f7c0b0e379c-x9-10014.sat.sanitized",
    "a5dc6226e4c0bebb06926efe55640995-mdp-36-10-sat",
    "a9cb77454c6cfdf4092fb304d3aae8b7-mdp-32-16-sat",
    "ab3438b504b296fcee78ec9e71969863-mdp-36-14-sat",
    "aceab5a3452e2901e645065bda3e8847-lru_8.sanitized",
    "adf6dacdd64c93f9de1aa0eadf427faa-circuit_48in64out_with_800gates_4in4out_dist128_seed1.sanitized",
    "ae9522ea003ea9f75891b2d37a5e264b-srhd-sgi-m37-q446.25-n35-p30-s33692332",
    "af05a6b68a1cff165b684d9ff0ae3b3b-x9-12098.sat.sanitized",
    "af750c18578d52e60472315692ad83c0-si2-b03m-m800-03",
    "b3167d999edd81291f33636464f2f8e6-Folkman-190-104806020.sanitized",
    "b44ea915362c3a140269003d45b1d053-x9-11034.sat.sanitized",
    "b68ae7866df5e852c3acb97a46da2faf-circuit_48in64out_with_1000gates_4in4out_dist128_seed4.sanitized",
    "b8c7c777e76995e5bf7b517f2db234ba-noL-11-16.sanitized",
    "bbfed8974655bca520259deb10d2347b-x9-09054.sat.sanitized",
    "bd12a2b66110451b050bd5d2943b1854-ITC2021_Early_10.xml",
    "be18894105e006399cc018abc14b204f-af-synthesis_stb_50_40_9_sat",
    "be6411f4784a3c879886dda807cdc607-j3037_10_mdd_b",
    "c0293283432a9b15cd743702163f5184-mp1-Nb7T42",
    "c214f1eb2576af00e3fb09f7d0305764-64_150.sanitized",
    "c2bfe541b7cff948fa3193e9ca0eddee-frb45-21-2.used-as.sat04-884",
    "c5a98231dd54cbca06135293bb7e1985-x9-11053.sat.sanitized",
    "c5ae0ec49de0959cd14431ce851c14f8-Circuit_multiplier22",
    "c73edc350cfa8e07af58db50054aea45-noL-11-12.sanitized",
    "c801a020a6c8bc3c287fea495203b114-worker_20_40_20_0.95",
    "c82eee3badbc8432dad72d1d575a0ea6-preimage_80r_495m_160h_seed_379",
    "c8e64404361f2426490d39459832c66a-64_25.sanitized",
    "ca14adcb9296a7b31d7815c2ed16d0f1-ITC2021_Early_3.xml",
    "cccee4b0d4c70a5d5422663e2d8887da-1-ET-512-K-96.sanitized",
    "cd33a862b81ba7b887845d3510c41c62-MASG0_72_keystream76_0",
    "cd361d33986dccd7f2d86016d6c35241-ecarev-110-4099-22-30-7",
    "cdce6277b01ae06ddb95468c5f05de71-simon-r17-0.sanitized",
    "cdd131110acc861a5a01fae6c4936c91-6g_6color_366_050_04",
    "d02fae1e84cfbe799c792ba237f08f66-exam_flat_0.04_2018_3",
    "d11944fbca2dd6540f18bd05b6ccda0c-mdp-32-14-sat",
    "d1940d3d830eb16a7d2270ca4af4acba-mdp-28-11-sat",
    "d3893e43819a907055a84e48a6ee97ba-g2-ak128boothbg2msaig",
    "d40a68825bdbcdd7642b249325a7b6a2-Folkman-180-5383714.sanitized",
    "da929c2aefde5e59878ad87c4323e581-pcmax-scheduling-m12-8049-55035-SAT.sanitized",
    "db15a85651e0d941a11bf8640625edd8-mdp-32-11-sat",
    "de7a6b03999e2bc5bd750831c2662a4d-noL-11-18.sanitized",
    "df1bd67978b9b0ec1d326ba174bc273c-x9-12021.sat.sanitized",
    "e067414e153ee98a7842bd6d6dafeee5-af-synthesis_stb_50_200_0_sat",
    "e0bf26a7527cd162c7d3016d4b2ab9fb-md5_48_1",
    "e2deb375e56da2360ecd08fc1179fb7d-circuit_48in24out_with_100gates_7in7out_dist128_seed1.sanitized",
    "e371cd7cdde3e7ccb9834290fd4a92d0-32_350.sanitized",
    "e481a97a93fd6b4303f39024d19c2867-j3037_1_gmto_b",
    "e6cdc2687fa53506021f05b60ad0c6a2-GracefulGraph-K05-P02_c18",
    "e7248b57a310ad461924eb17956cdf3a-Folkman-190-358004741.sanitized",
    "e85fb114c33f450dc2622c78bc6fa019-lru_7.sanitized",
    "e99e266b422513a2898c13898a1de501-rbsat-v760c43649gyes9",
    "ecca77b5350eca6a4323edd5b38208c6-004",
    "eda4aa84aeeb306468396fa82a6bba5a-pb_300_05_lb_17",
    "eddd68e14d69cce7190b99f4e7abdafb-x9-10098.sat.sanitized",
    "eed5189b73738270ae3fdb8b33bf31c8-Folkman-180-11710376.sanitized",
    "ef16970ab9da31165d3c401ff9b29168-Folkman-185-152478531.sanitized",
    "f054205a7cef98e5021016f864c69816-summle_X11112_steps6_I1-2-2-4-4-8-25-100",
    "f32bb347996c351bc3e9a91c58e8601d-DLTM_twitter774_83_17",
    "f48735588e3515135f039e8bc8efaee5-asconhashv12_opt64_H11_M2-MxJOnbQIXNd_m5_6.c",
    "f50eaf02a8041510b64104998cc81d2f-sted5_0x24204-50",
    "f561c52b987bdb9031a477864070b759-Ptn-7824-b18",
    "f746dae2050dd4aa48bcd53e8bd897b4-ex065_25",
    "f7e855b18105170b0718086d3f5b5923-j3045_10_rggt_b",
    "f86dad4ba35369eb720a0c9ddc45037a-combined-crypto1-wff-seed-1-wffvars-450-cryptocplx-40-overlap-2",
    "fa50d69adc71fe4daf7f9088cd02864a-circuit_32in64out_with_150gates_6in6out_dist256_seed1.sanitized",
    "ff9e9b01d50d01ecb6740472d7dd36cd-1-ZC-512-K-61.sanitized"
]

URI_FILE = "dataset/track_main_2024.uri"
TARGET_ROOT = "dataset/sat_cnf_2024_satisfiable"

def download_and_organize():
    # Check if the URI file exists
    if not os.path.exists(URI_FILE):
        print(f"ERROR: {URI_FILE} file not found!")
        return

    # 1. Build a mapping from hash → download URL
    url_map = {}
    with open(URI_FILE, "r") as f:
        for line in f:
            url = line.strip()
            if not url:
                continue
            # Extract the 32-character hash from the URL path
            for part in url.split('/'):
                clean_part = part.split('?')[0]
                if len(clean_part) == 32:
                    url_map[clean_part] = url

    # 2. Download and decompress each instance
    for full_name in instances:
        file_hash = full_name.split('-')[0]
        real_url = url_map.get(file_hash)

        if not real_url:
            print(f"ERROR: Failed to match hash: {file_hash}")
            continue

        save_dir = os.path.join(TARGET_ROOT, full_name)
        os.makedirs(save_dir, exist_ok=True)

        # Final CNF path and temporary compressed file path
        cnf_path = os.path.join(save_dir, f"{full_name}.cnf")
        temp_xz_path = cnf_path + ".xz"

        # Skip if already downloaded and extracted
        if os.path.exists(cnf_path):
            print(f"Already processed: {full_name}")
            continue

        print(f"Downloading: {full_name}...")
        try:
            res = requests.get(real_url, stream=True, timeout=60, verify=False)
            if res.status_code == 200:
                # A. Save the downloaded file as a temporary .xz archive
                with open(temp_xz_path, 'wb') as f:
                    for chunk in res.iter_content(chunk_size=1024*1024):
                        f.write(chunk)

                # B. Decompress the .xz file
                print(f"Decompressing...")
                try:
                    with lzma.open(temp_xz_path, 'rb') as f_in:
                        with open(cnf_path, 'wb') as f_out:
                            shutil.copyfileobj(f_in, f_out)
                    print(f"Done: {cnf_path}")
                except Exception as lzma_err:
                    # If decompression fails, assume the file was not compressed
                    print(f"ERROR: Decompression failed (file may not be compressed): {lzma_err}")
                    os.rename(temp_xz_path, cnf_path)

                # C. Remove the temporary compressed file
                if os.path.exists(temp_xz_path):
                    os.remove(temp_xz_path)
            else:
                print(f"ERROR: HTTP {res.status_code} error")
        except Exception as e:
            print(f"ERROR: Process error: {e}")

if __name__ == "__main__":
    download_and_organize()